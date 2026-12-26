import unittest
from zlib import crc32
from tools.field_replay import Map,Lane,Keys,Decisions,collect,verify,HEADER,CHECK,OBS_BYTES,record


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city=Map()
        cls.lane=Lane("b17_arcade",hz=10)
        cls.blob,=collect([cls.lane],cls.city)

    def test_roundtrip(self):
        self.assertEqual(verify(self.blob,self.city)["end"],"finish")
        self.assertEqual(collect([self.lane],self.city)[0],self.blob)

    def test_wrong_length(self):
        for blob in (b"",self.blob[:-1],self.blob+b"x",b"z"*(1024*1024+1)):
            with self.assertRaises(ValueError):
                verify(blob,self.city)

    def test_checksum(self):
        blob=bytearray(self.blob)
        blob[-10]^=1
        with self.assertRaisesRegex(ValueError,"checksum"):
            verify(bytes(blob),self.city)

    def test_valid_checksum_is_insufficient(self):
        raw=self.blob[:-CHECK.size]
        _,size,_=HEADER.unpack_from(raw)
        initial=HEADER.size+size
        action=initial+OBS_BYTES
        for offset in (0,initial,action,action+1,action+2,action+20,len(raw)-1):
            bad=bytearray(raw)
            bad[offset]^=128
            with self.assertRaises(ValueError):
                verify(bytes(bad)+CHECK.pack(crc32(bad)),self.city)
        for bad in (raw+b"x",raw[:-3],raw.replace(b"public",b"bogus!")):
            with self.assertRaises(ValueError):
                verify(bad+CHECK.pack(crc32(bad)),self.city)

    def test_partial_and_discontinuous(self):
        group=Decisions([self.lane],self.city)
        t,=group.step([Keys(w=True)])
        for rows in ([],[t],[t,t]):
            with self.assertRaises(ValueError):
                record(self.lane,rows)

    def test_negative_outcome(self):
        lane=Lane("steps",hz=10,yaw=90)
        group=Decisions([lane],self.city)
        rows=[]
        while not group.finished:
            rows.extend(group.step([Keys(w=True)]))
        result=verify(record(lane,rows),self.city)
        self.assertEqual(result["end"],"fall")

    def test_nondefault(self):
        lanes=[Lane("steps",True,"legacy",15,-5,42),Lane("market",False,"single_jump_candidate",30)]
        for lane,blob in zip(lanes,collect(lanes,self.city),strict=True):
            result=verify(blob,self.city)
            self.assertEqual(result["profile"],lane.profile)
            self.assertEqual(result["hz"],lane.hz)
