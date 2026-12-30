"""Two small M9 product deltas over immutable M7 sources. No selector changes."""
def rewrite(name,data):
    def substitute(old,new):
        nonlocal data
        assert data.count(old.encode())==1
        data=data.replace(old.encode(),new.encode())
    if name=='math7_store.py':
        substitute('            self.open(c,{})',"""            # A first turn may stop after its grant row but before its first job.
            with self.h.db() as db:
                joint=db.execute('SELECT terms FROM joint WHERE case_id=?',(c,)).fetchone()
                require(not db.execute('SELECT 1 FROM attempts WHERE case_id=?',(c,)).fetchone(),
                        'initial_attempt')
            if joint is None:
                self.open(c,{})
            else:
                require(joint==(digest(g),),'initial_grant')""")
        substitute("""        self.h.save_job(job,new=True)
        require(self.h.prior_job(turn,SCOPE)==job and doc.verify(self.card,EVENT,signed)==self.event,'saved')
        s['previous']=digest(job)
        with self.h.db() as db:
            self.save(db)""","""        require(doc.verify(self.card,EVENT,signed)==self.event,'signed_event')
        s['previous']=digest(job)
        with self.h.db() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('INSERT INTO jobs VALUES(?,?)',(job['id'],raw(job)))
            self.save(db)
            require(db.execute('SELECT body FROM jobs WHERE id=?',(job['id'],)).fetchone()
                    ==(raw(job),),'saved')""")
    if name=='math7_path.py':
        substitute("""                           (q['ticket'],c,COVER,0,raw(signed),None,'pending'))
            s['post']=self.exchange(signed)""","""                           (q['ticket'],c,COVER,0,raw(signed),None,'pending'))
                self.save(db)
            s['post']=self.exchange(signed)""")
    return data
