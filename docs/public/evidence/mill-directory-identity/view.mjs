// Presentation of verified facts only. No client scripting or network requests.
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const code=s=>'<code>'+esc(s)+'</code>';
const money=n=>(n/100).toFixed(2);
const utc=ns=>new Date(Number(ns/1000000n)).toISOString().replace('T',' ').replace('Z',' UTC');
const table=(rows)=>'<dl>'+rows.map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+code(v)+'</dd>').join('')+'</dl>';
const short=x=>x.match(/.{8}/g).join(' ');
const purpose={
    IDENTITY_PROBE:'Check B before granting SEARCH',
    FIRST_PRODUCT:'Find the product',
    FRESHNESS_RECHECK:'Recheck the listing before opening it',
    SUPPLIER_READ:'Read the signed mill offer'
};
export function page({rows,plan,zero,old,digest,raw,witness,digestFile}){
    const names=['Address only','Matching fingerprint','Conflicting fingerprint'];
    const {card,offer,policy}=plan;
    const t=offer.value.terms;
    const m=rows.find(row=>row.rep.supplier_read);
    const yes=m.rep.comparison==='MATCH'&&!!m.rep.search_scope;
    const cost=money(t.price_minor);
    const summary=['Input','Operator','Home SEARCH','Flour requests','Matches'];
    const dash='—';
    const status=rep=>rep.matches===null?dash:rep.matches;
    const count=rep=>rep.requests.filter(x=>x.words?.includes('flour')).length;
    const decision=rep=>({APPROVE_SEARCH:'Consented',NO_IDENTITY:'No identity',WITHHOLD:'Withheld'})[rep.operator];
    const comparison=rep=>({MISSING:'Missing evidence',MATCH:'Exact match',CONFLICT:'Different values'})[rep.comparison];
    function panel({r,rep,journal},i){
        const match=rep.comparison==='MATCH', absent=rep.comparison==='MISSING';
        const phrase=absent?'An address cannot identify B':match?'The two fingerprints match':'The fingerprints disagree';
        const expected=rep.reference;
        const presented=absent?null:r.actions[0].response.key;
        const ids=journal.map(x=>[x.kind,x.id]);
        const result=rep.supplier_read?journal.at(-1):null;
        const details=[
            ['Snapshot',r.restore.manifest],['Installation policy',r.ready.data.state.policy],['Endpoint',r.address??plan.address],
            ['Start',utc(r.ready.data.began)],['Stop',utc(r.closed.data.end)],
            ['Card SHA-256',absent?'No card supplied':digest(r.actions[0].request.value)],['Comparison',rep.comparison],
            ['Operator',rep.operator],['Reachability',rep.reachability],
            ['Scope',rep.search_scope??'No grant'],['Trace',rep.observer],['B child record',r.pre.directory.child],['Mill instance',r.pre.supplier.instance],['Product count',rep.matches??'null'],
            ...ids
        ];
        if(result)details.push(['Case',journal[3].case],['Valid through',utc(BigInt(journal[1].until)*1000000000n)+' (exclusive)'],
            ['Verdict',result.verdict.reason],['Signed answer',digest(result.proof.reply.value.result.offer)]);
        const requests=rep.requests.map((q,j)=>{
            const dial=r.closed.data.traffic[j*3],msg=r.closed.data.traffic[j*3+1].value;
            return '<li><b>'+purpose[q.purpose]+'</b>'+table([
                ['Home call',dial.caller+' · line '+dial.line],
                ['Operation',q.operation],['Terms',q.words?raw(q.words):'Signed one-bag request'],
                ['Nonce',msg.nonce],['Request hash',q.request],['Verified reply',q.reply]])+'</li>';
        }).join('');
        return '<section class="panel" id="v'+i+'" aria-labelledby="title'+i+'">'+
            '<div class="head"><h2 id="title'+i+'">'+phrase+'</h2><strong>'+comparison(rep)+'</strong></div>'+
            '<p>'+(absent?'Home recorded IDENTITY_REQUIRED. The address gave the kitchen a place to connect, but no key to check.':
                match?'The operator compared all 64 digits. Home still showed no permission until the operator chose SEARCH and B answered the identity check.':
                'The same B card passed inspection. The operator withheld consent because the reference differed. The mill was still listed. Home never received a trust action.')+'</p>'+
            '<div class="pair"><div><b>Expected · '+(expected?plan.ordered_sources[i]+' certificate':'none supplied')+'</b>'+
            code(expected?short(expected):'— No reference')+'</div><div><b>Presented · '+(presented?'verified B card':'address only')+'</b>'+
            code(presented?short(presented):'— No card')+'</div></div>'+
            '<ol class="steps"><li><b>'+decision(rep)+'</b>'+(absent?'No full identity to compare.':match?'Read-only search requested.':'The reference belongs to a separate test identity.')+'</li>'+
            '<li><b>'+(rep.search_scope?'SEARCH granted':'No SEARCH permission')+'</b>'+
            (rep.search_scope?'B signed a reply to the empty challenge before Home saved the grant.':'No challenge. The kitchen did not test whether B was reachable.')+'</li>'+
            '<li><b>'+(rep.matches===null?dash+' Matches unknown':rep.matches+' verified match')+'</b>'+
            (result?count(rep)+' flour requests, including a freshness recheck. The signed offer fit the rule.':
            rep.product_sent?'No verified reply arrived.':'No product query left the kitchen. Nothing was counted.')+'</li></ol>'+
            '<p class="readout"><b>Signed offer</b> '+(result?esc(result.verdict.reason)+' · '+esc(t.price_minor)+' '+esc(t.currency)+' cents for one '+esc(t.unit)+' · read only.':'— No supplier request. The offer was not read.')+'</p>'+
            '<details><summary>Inspect this record</summary>'+table(details)+
            (requests?'<h3>Signed exchanges in order</h3><ol>'+requests+'</ol>':'<p>No observed dial or application frame in this interval.</p>')+
            '<h3>Fixed terms in the lab</h3><p>Only a completed supplier read delivered these terms to the kitchen.</p>'+
            table([['Mill',offer.value.owner],['Seller key',plan.listing.value.endpoint.signer],
            ['Listing',plan.listing_sha256],['Document',plan.document_sha256],['Terms',raw(t)],
            ['Attribute',plan.credential.value.attribute],['Expires',utc(BigInt(offer.value.until)*1000000000n)],
            ['Witnessed plan',witness.plan]])+
            '<a href="evidence/trials.json">Home records</a> · <a href="evidence/plan.json">Signed terms and certificates</a></details></section>';
    }
    const tr=rows.map(({rep},i)=>'<tr><th scope="row">'+names[i]+'</th>'+
        [decision(rep),rep.search_scope?'Granted':'None',count(rep)?'1 + '+(count(rep)-1)+' recheck':'None sent',status(rep)]
        .map((x,j)=>'<td data-label="'+summary[j+1]+'">'+x+'</td>').join('')+'</tr>').join('');
    const radios=names.map((n,i)=>'<input type="radio" class="sr" id="s'+i+'" name="trial" '+(rows[i].rep.search_scope?'checked ':'')+'aria-controls="v'+i+'">').join('');
    const labels=names.map((n,i)=>'<label for="s'+i+'">'+n+'</label>').join('');
    const title='How did the kitchen know it was B?';
    if(!yes)throw Error('Missing observation');
    const z=zero.proof;
    return '<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'+
    '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'+
    '<title>'+title+'</title><style>'+"*{box-sizing:border-box}\n:root{color-scheme:light;--paper:#f6f3e9;--ink:#123c3c;--deep:#103638;--gold:#f2bb57;--dim:#46605e;--line:#cfcfc1}\nbody{margin:0;background:var(--paper);color:var(--ink);font:17px/1.48 -apple-system,BlinkMacSystemFont,\"Segoe UI\",sans-serif}\nmain,header>div,footer{width:min(1100px,92%);margin:auto}\nheader{background:var(--deep);color:#fffbed;border-top:6px solid var(--gold)}\nheader>div{display:flex;align-items:center;gap:30px;padding:28px 0}\n.brand{color:#ffda90;font-size:.77rem;letter-spacing:.16em;font-weight:750;text-transform:uppercase}\nh1,h2,h3,p{margin:0}\nh1,h2,h3{font-family:Georgia,\"Times New Roman\",serif;font-weight:500;line-height:1.12}\nh1{font-size:clamp(2.35rem,4.45vw,3.5rem);letter-spacing:-.035em;margin:9px 0 13px}\nheader p{color:#e4ede7;max-width:78ch}\nsvg{width:116px;flex:none}\nfieldset{min-width:0;margin:0;padding:0;border:0;position:relative}\nlegend,.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}\nnav{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:22px 0 12px}\nlabel{padding:14px 8px;border-radius:7px;border:1px solid #aebcb2;background:#fffdf6;font-weight:650;cursor:pointer;text-align:center}\nlabel:hover{background:#f9e7bc}\nlabel:before{content:\"○\";margin-right:9px}\n#s0:checked~nav [for=s0],#s1:checked~nav [for=s1],#s2:checked~nav [for=s2]{background:var(--deep);border-color:var(--deep);color:white;box-shadow:inset 0 -4px var(--gold)}\n#s0:checked~nav [for=s0]:before,#s1:checked~nav [for=s1]:before,#s2:checked~nav [for=s2]:before{content:\"●\";color:var(--gold)}\n#s0:focus-visible~nav [for=s0],#s1:focus-visible~nav [for=s1],#s2:focus-visible~nav [for=s2],summary:focus-visible,a:focus-visible{outline:3px solid #b14b15;outline-offset:3px}\n.panel{display:none;background:#fffef9;border:1px solid var(--line);border-radius:10px;padding:22px 25px 16px}\n#s0:checked~#v0,#s1:checked~#v1,#s2:checked~#v2{display:block}\n.head{display:flex;gap:24px;align-items:baseline;justify-content:space-between}\nh2{font-size:clamp(1.55rem,2.6vw,2rem)}\n.head strong{font-size:1rem;white-space:nowrap;color:#764111;background:#faebcb;border-radius:6px;padding:4px 10px}\n.panel>p{margin:8px 0 16px;max-width:90ch}\n.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}\n.pair>div{background:#edf2eb;border-left:3px solid #598c78;padding:9px 14px;min-width:0}\n.pair b{font-size:.9rem;display:block}\ncode{font: .92rem/1.6 ui-monospace,Menlo,Consolas,monospace;overflow-wrap:anywhere}\n.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;list-style:none;counter-reset:n;padding:0;margin:18px 0 14px;font-size:.94rem}\n.steps li{counter-increment:n}\n.steps b{display:block;margin-bottom:3px}\n.steps b:before{content:counter(n);display:inline-block;margin-right:8px;color:#f7f2df;background:#285e59;text-align:center;border-radius:50%;width:1.48em;font-size:.84rem}\n.readout{background:#f6edd6;padding:9px 12px;border-left:3px solid #bc832c}.readout b{margin-right:12px}details{border-top:1px solid var(--line);padding-top:10px;font-size:.94rem;overflow-wrap:anywhere}\nsummary{width:fit-content;cursor:pointer;font-weight:700;color:#145854}\ndl{display:grid;grid-template-columns:9em 1fr;gap:4px}\ndd{margin:0}\ndt{font-weight:650}\nli+li:not(.steps li){margin-top:10px}\n.compare{margin:24px 0 18px}\ntable{width:100%;border-collapse:collapse;font-size:.95rem}\ntd,th{text-align:left;padding:8px 9px;border-bottom:1px solid var(--line)}\nthead th{color:var(--dim);font-size:.83rem}\ntbody tr:nth-child(even){background:#e2ece1}\ntd:last-child{font-weight:750}\n.compare p{font-size:.94rem;margin:8px 0}\naside{border-left:5px solid #c88e33;background:#fff6da;padding:20px 25px}\naside p{margin:8px 0 12px}\nfooter{padding:22px 0 38px;font-size:.91rem;color:var(--dim)}\na{color:#125651;text-underline-offset:3px}\n@media(max-width:830px){svg{display:none}header>div{padding:22px 0}.steps{gap:10px}.head{display:block}.head strong{display:inline-block;margin-top:8px}.pair{grid-template-columns:1fr}table{font-size:.86rem}}\n@media(max-width:650px){nav{grid-template-columns:1fr;gap:6px;margin:14px 0 10px}label{text-align:left;padding:10px 12px}.panel,aside{padding:15px}.steps,dl{display:block}.steps li+li,dt{margin-top:10px}thead{position:absolute;clip-path:inset(50%);height:1px;overflow:hidden}tbody,table,tr,td,th{display:block}tr{border:1px solid var(--line);padding:8px}td,th{border:none;padding:2px 5px}td:before{content:attr(data-label) \"  \";font-weight:400;display:inline-block;width:48%}th{font-size:1rem}code{font-size:.85rem}.pair>div{padding:8px 10px}}\n@media print{nav{display:none}.panel{display:block;break-inside:avoid;margin:15px 0}.compare,aside{break-inside:avoid}}"+'</style></head><body>'+
    '<header><div><svg viewBox="0 0 130 125" aria-hidden="true" fill="none" stroke="#f6ca80" stroke-width="3.4" stroke-linejoin="round" stroke-linecap="round">'+
    '<path d="M5 108 Q35 98 67 108 T125 107 M22 117 Q46 110 65 117 M43 102 L52 55 68 43 81 55 89 110 M62 104 V88 Q68 81 73 88 V106 M55 73 H80"/>'+
    '<g fill="#103638"><path d="M68 45 L37 9 26 22 68 45 99 81 110 68Z M68 45 L104 14 117 25 68 45 32 76 19 65Z"/><circle cx="68" cy="45" r="5" fill="#f6ca80"/></g></svg>'+
    '<div><div class="brand">Green · Mill study &nbsp; / &nbsp; M1b &nbsp; · &nbsp; Recorded runs</div><h1>'+title+'</h1>'+
    '<p>One kitchen snapshot. Three fresh processes. One B identity. One set of signed terms from '+esc(offer.value.owner)+' for '+cost+' '+esc(t.currency)+'. The rule required an inspected supplier, one '+esc(t.unit)+' of wheat flour, local pickup and a '+money(policy.policy.ceiling_minor)+' ceiling.</p></div></div></header>'+
    '<main><fieldset><legend>Compare the three recorded inputs</legend>'+radios+'<nav aria-label="Select evidence">'+labels+'</nav>'+rows.map(panel).join('')+'</fieldset>'+
    '<section class="compare"><h2>Same question, different evidence</h2><table><thead><tr>'+summary.map(s=>'<th scope="col">'+s+'</th>').join('')+
    '</tr></thead><tbody>'+tr+'</tbody></table><p><b>— means no product count.</b> A missing reference and a conflicting one give different reasons to withhold consent. Neither establishes an empty directory.</p><p><b>Why ask twice?</b> The first flour request found the listing. The second checked it was current before the kitchen asked the mill for its signed offer. The empty identity check and the mill read were separate exchanges.</p><p>The same B process and mill listener were observed before and after all three positions. The mill withdrew only after the last kitchen closed.</p></section>'+
    '<aside><h2>What does zero look like?</h2><p><b>'+zero.matches.length+' matches · Directory A · '+utc(z.ended_ns).slice(0,10)+' UTC</b>. After withdrawal, an earlier kitchen sent a flour query and verified A’s signed empty reply. That is a measured zero, outside the three B runs.</p>'+
    '<details><summary>Inspect this record</summary>'+table([['Directory A',zero.directory.signer],['Search',zero.id],['Terms',raw(z.request.data)],['Request',digest(z.request)],['Signed reply',digest(z.reply)],['Advertisements',raw(z.reply.value.result.advertisements)],['Published file',digestFile]])+
    '<a href="evidence/move.json">Earlier evidence · removed[2]</a></details></aside></main>'+
    '<footer>In the original study, both screens were checked against a short code from the exported card. Here, an owner-side witness read the public certificates before the kitchen saw a card. A programmatic operator made the decision through Home actions. This page replays the evidence. The lab shares one administrator. These checks do not establish real-world ownership. No purchase was authorized. <br><a href="METHOD.md">Method and limits</a> · <a href="README.md">Verify offline</a> · <a href="evidence/observations.json">Observations</a></footer></body></html>\n';
}
