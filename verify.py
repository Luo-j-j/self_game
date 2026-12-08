import json, random, threading, unittest
from concurrent.futures import ThreadPoolExecutor
from urllib.request import build_opener,ProxyHandler,Request
from room import Arena
from rules.loot import CrateRule
from rules.regen import RegenRule
from web import ArenaServer,handler_class

class Checks(unittest.TestCase):
    def test_crates_team_score_and_round(self):
        rule=CrateRule(random.Random(42)); a=Arena([rule])
        p,_=a.join("甲",0,0,1); q,_=a.join("乙",1,0,1); e,_=a.join("丙",2,0,2)
        x,y,z=(a.players[i] for i in (p,q,e))
        a.set_mode("match",0)
        x.x=x.y=y.y=300; y.x=285; z.x=z.y=500
        a.step(1.6,0); self.assertTrue(rule.items)
        rule.items=[{"type":"crate","x":340,"y":300,"hp":2}]
        for i,t in enumerate((2,2.6),1):
            a.submit(p,i,0,0,True,t); a.step(t,0)
        self.assertEqual(y.hp,100)
        self.assertEqual(rule.items[0]["type"],"weapon")
        x.x=338; a.step(2.7,0); self.assertEqual(x.bonus_damage,16)
        z.x,z.y=400,300
        for i,t in enumerate((3.2,3.8),3):
            a.submit(p,i,0,0,True,t); a.step(t,0)
        self.assertEqual(z.hp,0)
        a.leave(p,4,"退出")
        self.assertEqual(json.loads(a._payload)["teams"][0],[1,"第 1 组",1])
        a.set_mode("match",5); self.assertEqual(sum(a.team_scores.values()),0)

    def test_regen_interval_chance_and_cap(self):
        rule=RegenRule(random.Random(7)); rule.chance=0.0
        a=Arena([rule]); p,_=a.join("甲",0,0,1); x=a.players[p]
        a.set_mode("match",0); a.step(0,0)
        a.submit(p,1,0,0,False,10.1); a.step(10.1,0)
        self.assertEqual(x.hp,100)
        rule.chance=1.0; x.hp=50
        a.submit(p,2,0,0,False,10.2); a.step(10.2,0)
        self.assertEqual(x.hp,50)
        a.submit(p,3,0,0,False,20.3); a.step(20.3,0)
        self.assertEqual(x.hp,52)
        x.hp=99
        a.submit(p,4,0,0,False,30.4); a.step(30.4,0)
        self.assertEqual(x.hp,100)
        x.hp=0; x.revive_at=1e9
        a.submit(p,5,0,0,False,40.5); a.step(40.5,0)
        self.assertEqual(x.hp,0)

    def test_feature_registry_no_crates_switch(self):
        from rules.features import make_features
        self.assertEqual([rule.key for rule in make_features()],["crates","regen"])
        self.assertEqual([rule.key for rule in make_features(no_crates=True)],["regen"])

    def test_room_capacity_and_http(self):
        a=Arena()
        with ArenaServer(("127.0.0.1",0),handler_class(a,["192.168.1.23"])) as server:
            t=threading.Thread(target=server.serve_forever,daemon=True); t.start()
            base=f"http://127.0.0.1:{server.server_port}"
            def ask(path,body=None):
                req=Request(base+path,None if body is None else json.dumps(body).encode(),{"Content-Type":"application/json"})
                with build_opener(ProxyHandler({})).open(req,timeout=8) as r:
                    return r.read()
            try:
                self.assertIn(b"type=\"module\"",ask("/"))
                self.assertTrue(ask("/net.js"))
                self.assertIn(f"192.168.1.23:{server.server_port}".encode(),ask("/api/room"))
                with ThreadPoolExecutor(max_workers=30) as pool:
                    seated=list(pool.map(lambda i: json.loads(ask("/api/join",{"name":f"学员{i}","role":i%6,"team":i//5+1})),range(30)))
                    self.assertEqual(len({p["id"] for p in seated}),30)
                self.assertEqual(len(json.loads(ask("/api/state"))["players"]),30)
            finally:
                server.shutdown();t.join()

if __name__=="__main__":
    unittest.main(verbosity=2)
