"""A listing is durable. Its connection and consent to reconnect are not."""
import json
import secrets
import threading
import time

from . import public_documents as p, anchored, outbound, home_public_terms as terms
from . import home_domain_package as pkg


def message(op, data):
    return dict(version=p.VERSION,operation=op,nonce=secrets.token_hex(32),data=data)


def record(active,row):
    # This body is committed in domain_listing before the first possible network write.
    ad=row["listing"]
    command=message("PUBLISH",dict(ad=ad))
    row["continuity"]=dict(publication=command,stop=None,withdraw=None,attempts=[])
    active["envelope"]=command


def connected(server):
    return bool(server and server.thread and server.thread.is_alive()
                and not server.stop.is_set() and server.conn and server.conn.fileno()>=0)


def state(d,name,row):
    ad=row["listing"]["value"]
    info=row["continuity"]
    route,=row["routes"].values()
    online=connected(d.active.get(name,{}).get("server"))
    current=time.time()<ad["until"]
    if info["stop"]:
        label="STOP_PENDING"
    elif not current:
        label="EXPIRED"
    elif online and route["state"]=="PUBLISHED":
        label="CONNECTED"
    elif route["state"]=="UNKNOWN":
        label="UNCONFIRMED"
    else:
        label="DISCONNECTED"
    return dict(domain=name,listing=p.digest(row["listing"]),revision=ad["revision"],
                name=ad["owner"],until=ad["until"],status=label)


def mark_stopped(d,domain):
    # Caller holds commands and lock. Persist the veto before closing any socket.
    with d.db() as db:
        db.execute("BEGIN IMMEDIATE")
        for name,rev,row in d.unsettled(db,domain):
            if "continuity" not in row:continue
            info=row["continuity"]
            if info["stop"] is None:
                info["stop"]=dict(at_ns=time.time_ns(),listing=p.digest(row["listing"]),owner=d.owner())
                db.execute("UPDATE domain_listing SET body=? WHERE domain=? AND revision=?",
                           (p.raw(row),name,rev))


def validate_row(d,name,row,*,live):
    ad=p.advertisement(row["listing"],current=live)
    policy=row["policy"]
    mat=policy["material"]
    route,=row["routes"].values()
    card=route["card"]
    pub=row["continuity"]["publication"]
    p.shape(pub,"version operation nonce data")
    p.digest_format(pub["nonce"])
    p.require(pub==dict(version=p.VERSION,operation="PUBLISH",nonce=pub["nonce"],data=dict(ad=row["listing"]))
              and mat["domain"]==name and mat["revision"]==ad["revision"] and mat["until"]==ad["until"]
              and p.digest(policy)==ad["policy"] and policy["card"]==ad["endpoint"]
              and ad["endpoint"]["port"]==outbound.ROUTE and ad["descriptor"]["reserve"] is None
              and mat["reserve"] is None and mat["directory"]==p.digest(card)
              and all(mat[k]==v for k,v in d.owner().items()),"public_listing_owner")
    p.require(policy["root_review"]["result"]["decision"]=="ACCEPT","public_directory_scope")
    store=d.home.folder/"domain-services"/name
    p.require(store.exists() and p.certificate_for(store)==ad["endpoint"]["certificate"],
              "public_directory_identity")
    if not live:return card,route,store,None
    p.require(not row["continuity"]["stop"] and not row["continuity"]["withdraw"]
              and not row.get("withdrawal") and route["state"] in ("PUBLISHED","UNKNOWN")
              and mat["issued"]==ad["issued"] and time.time()<min(mat["until"],d.lease()),
              "public_directory_scope")
    start=route["log"][0]
    p.require(start["operation"]=="PUBLISH" and start["listing"]==p.digest(row["listing"])
              and start["consent"]["decision"]==policy["root_review"]["result"]["decision_id"]
              and start["owner"]==d.owner(),"public_directory_scope")
    # Verify the original decision as history. Never populate Discovery.live.
    src=d.discovery.get(start["consent"]["scope"],"SOURCE")
    profile=src["profile"]
    p.require(src["action"]=="PLACE" and src["card"]==card and d.discovery.origin(src)
              and mat["until"]<=src["until"] and profile["release"]==d.discovery.settings(),
              "public_directory_identity")
    anchored.validate(profile,live=True)
    with d.db() as db:
        raw,data,details,_,admission=d.package(db,mat["id"])
        p.require(p.digest(admission)==mat["admission"] and admission["until"]>=mat["until"] and
                  details["package_sha256"]==ad["descriptor"]["package_sha256"] and
                  details["domain"]==name and details["runtime"]==pkg.RELATION,
                  "public_domain_admission_changed")
        src=pkg.load(raw,data)[1]["source"]
        available=d.count(db,name,src["item"],src["total"])
        expected=terms.subject(row["listing"],mat["terms"],src,pkg.sha(data),available)
        p.require(p.verify(ad["endpoint"],expected["schema"],row["document"])==expected,
                  "public_document_origin")
    return card,route,store,profile


def original(card,msg,reply):
    v=p.verify(card,"reply."+msg["operation"],reply)
    p.shape(v,"nonce request_sha256 received_ns finished_ns result")
    p.require(v["nonce"]==msg["nonce"] and v["request_sha256"]==p.digest(msg)
              and type(v["received_ns"]) is int and type(v["finished_ns"]) is int
              and v["received_ns"]<=v["finished_ns"],"public_reply_join")
    return v["result"]


def checked(card, row, result):
    info=row["continuity"]
    tag=p.digest(row["listing"])
    p.shape(result,"state listing original withdrawal")
    p.require(result["listing"]==tag and result["state"] in ("LISTED","EXPIRED","REMOVED"),
              "public_directory_check_first")
    ack=original(card,info["publication"],result["original"])
    p.require(ack["advertisement"]==tag and ack["decision"],"public_domain_listing_ack")
    route,=row["routes"].values()
    proof=route["log"][0].get("proof")
    if proof:
        p.require(proof["reply"]==result["original"],"public_domain_listing_ack")
    p.require(info.get("original",result["original"])==result["original"],"public_domain_listing_ack")
    info["original"]=result["original"]
    if result["state"]=="REMOVED":
        p.require(info["stop"] and info["withdraw"] and
                  original(card,info["withdraw"],result["withdrawal"])==dict(withdrawn=tag),
                  "public_domain_withdrawal_binding")
    else:
        p.require(result["withdrawal"] is None,"public_directory_placement")
    return result["state"]


def ask(d,name,row,owner,profile,op):
    info=row["continuity"]
    route,=row["routes"].values()
    card=route["card"]
    payload=dict(ad=row["listing"],publication=p.digest(info["publication"]))
    command=message(op,payload)
    journal=dict(operation=op,command=command,started_ns=time.time_ns(),state="UNKNOWN")
    info["attempts"].append(journal)
    d.discovery.save(name,row)
    conn=outbound.connect(d.discovery.settings(),card)
    try:
        result,span=outbound.exchange(conn,card,op,payload,owner=owner,authority=profile,command=command)
        answer=checked(card,row,result)
        journal.update(state=answer,proof=span)
        d.discovery.save(name,row)
        return answer,conn
    except BaseException:
        conn.close()
        raise


def restore(d,value):
    p.shape(value,"domain revision listing")
    name=pkg.domain_name(value["domain"])
    p.digest_format(value["listing"])
    with d.lock,d.db() as db:
        rows=d.unsettled(db,name)
        p.require(len(rows)==1,"public_directory_scope")
        _,revision,row=rows[0]
        p.require("continuity" in row and type(value["revision"]) is int and value["revision"]==revision
                  and p.digest(row["listing"])==value["listing"],"public_directory_placement")
        card,route,store,profile=validate_row(d,name,row,live=True)
        old=d.active.get(name)
        if old and connected(old["server"]):
            p.require(old["listing"]==row["listing"],"public_directory_placement")
            return dict(state="CONNECTED",repeated=True)
        d.active.pop(name,None)
    if old:old["server"].close()
    server=outbound.Owner(store,d.build.code_root,lambda op,data:d.serve(name,op,data))
    p.require(server.card==row["policy"]["card"],"public_service_owner_role")
    try:
        status,conn=ask(d,name,row,server,profile,"REJOIN")
    except (EOFError,OSError):
        return dict(state="UNREACHABLE")
    try:
        p.require(status=="LISTED","public_directory_check_first")
        with d.lock:
            anchored.validate(profile,live=True)
            p.advertisement(row["listing"])
            route["state"]="PUBLISHED"
            d.discovery.save(name,row)
            server.conn=conn
            server.thread=threading.Thread(target=server.work,args=(conn,row["listing"]),
                                           daemon=True,name="green-restored-offers")
            d.active[name]=dict(server=server,listing=row["listing"],document=row["document"],
                                policy=row["policy"],credential=None,field_profile=p.digest(profile),
                                publisher_profile=profile,publication=dict(listener=True))
            server.thread.start()
        return dict(state="CONNECTED",repeated=False,original=p.digest(row["continuity"]["original"]))
    except BaseException:
        conn.close()
        raise


def finish_stop(d,name,row):
    info=row["continuity"]
    p.require(info["stop"] and info["stop"]["listing"]==p.digest(row["listing"]),
              "public_directory_check_first")
    card,route,store,_=validate_row(d,name,row,live=False)
    # Recovery after a lost acknowledgement only checks the original operation.
    from types import SimpleNamespace
    try:
        status,check=ask(d,name,row,SimpleNamespace(store=store),None,"LISTING_STATUS")
        check.close()
        if status=="REMOVED":
            proof=info["attempts"][-1]["proof"]["reply"]["value"]["result"]["withdrawal"]
        else:
            if info["withdraw"] is not None:
                return False
            seller=row["listing"]["value"]["endpoint"]
            claim=p.sign(store,"owner.withdraw_listing",
                         dict(signer=seller["signer"],advertisement=p.digest(row["listing"])))
            data=dict(card=seller,request=claim)
            with outbound.connect(d.discovery.settings(),card) as conn:
                command=message("WITHDRAW",data)
                info["withdraw"]=command
                entry=dict(operation="WITHDRAW",command=command,state="UNKNOWN",started_ns=time.time_ns())
                info["attempts"].append(entry)
                d.discovery.save(name,row)
                result,span=outbound.exchange(conn,card,"WITHDRAW",data,command=command)
                p.require(result==dict(withdrawn=p.digest(row["listing"])),"public_domain_withdrawal_binding")
                entry.update(state="REMOVED",proof=span)
                proof=span["reply"]
    except (OSError,EOFError):
        return False
    route["state"]="REMOVED"
    row["withdrawal"]=dict(ended_ns=time.time_ns(),sources=[card["signer"]],receipt=proof)
    d.discovery.save(name,row)
    return True
