"""Operator enrollment of a separate, local document directory using public cards."""
import json
import os
from pathlib import Path
import runpy
import sys
import uuid

code=Path(__file__).resolve().parents[2]
boot=runpy.run_path(str(code/'config/pilot_cli.py'))
build=boot['admit_sources']()
boot['enter_environment'](build)
from app.home_peer_manager import CONTRACT,PACKAGE,await_file,launch,validate_roster,write_new

def main():
    os.umask(0o077)
    parent=Path(sys.argv[1]).resolve(strict=True)
    supplier=sys.argv[2:]==['--supplier']
    if sys.argv[2:] and not supplier:raise ValueError('directory_arguments')
    from app import supplier_peer_contract as stock
    contract,package=(stock.CONTRACT,stock.PACKAGE) if supplier else (CONTRACT,PACKAGE)
    folder=parent/(('Supplier directory ' if supplier else 'Laboratory directory ')+uuid.uuid4().hex)
    child=launch(code,build,folder,'directory',contract=contract)
    try:
        card=await_file(folder,'public.json',child)
        print('Paste the supplier public card and press Return.' if supplier else 'Paste the laboratory public card and press Return.',flush=True)
        owner=json.loads(input())
        print('Paste the kitchen public card and press Return.' if supplier else 'Paste the visitor public card and press Return.',flush=True)
        visitor=json.loads(input())
        implementation=owner.get('implementation') if supplier else None
        if implementation is not None:
            package=implementation['package']
        roster=dict(contract=contract,package=package,until=min(owner['until'],visitor['until']),
                    peers=dict(provider=owner['card'],station=visitor['card'],directory=card))
        if implementation is not None:
            roster['implementation']=implementation
        validate_roster(roster,'directory',card,roster['until'],contract=contract,package=package)
        write_new(folder/'enrolled.json',roster)
        await_file(folder,'ready.json',child)
        print('TRUSTED PUBLIC ROSTER '+json.dumps(roster,separators=(',',':')),flush=True)
        print('Keep this directory open. Press Return to stop it.',flush=True)
        input()
    finally:
        write_new(folder/'stop.request',{})
        child.wait()

if __name__=='__main__':main()
