"""Exam-only enumeration, matched against the precommitted independent digest."""
import hashlib
import json

def reference():
    out=[]
    for gsm in range(130,180):
        # One quantum equals a tenth of a milligram.
        book=60*210*297*gsm//100+1100000
        assert 60*210*297*gsm%100==0
        cap=max(k for k in range(1,21) if 4000000+book*k<=120000000)
        for n in range(1,161):
            parcels=[]
            for i in range(n):
                if not parcels or parcels[-1]==cap:
                    parcels.append(0)
                parcels[-1]+=1
            out.append(320*cap+16*parcels[-1]+len(parcels))
    assert hashlib.sha256(json.dumps(out,separators=(',',':')).encode()).hexdigest()=='4622895d5f4dc1273993a2b7a9d2de03bfeb8b5689bf9da46e8b6245f8d50cb8'
    return out
