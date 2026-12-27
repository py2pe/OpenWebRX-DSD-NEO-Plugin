# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from test_plugin import control

class ControlTests(unittest.TestCase):
    def setUp(self):
        self.now=100
        self.e=control.ControlEvidence(400000000,lambda:self.now)
    def feed(self, protocol, **kwargs):
        d=dict(schema=1,epoch=1,family=control.FAMILY[protocol],
               dmr_signal=0,dmr_tscc=0,p25_tsbk=0,p25_lcch=0,tetra_main=0)
        d.update(kwargs)
        self.e.consume(dict(owrx_control=d,owrx_tetra=dict(schema=2,mode=1)),protocol)
        return self.e.snapshot()
    def test_dmr_evidence(self):
        self.assertIsNone(self.feed("DMR",dmr_signal=0))
        self.assertEqual(self.feed("DMR",dmr_signal=2,dmr_trunk=2,rest_lsn=1)["role"],"control_signaling")
        self.assertEqual(self.feed("DMR",dmr_signal=3,dmr_tscc=2,control_hz=400000000)["role"],"control")
    def test_dmr_wrong_frequency(self):
        self.feed("DMR",dmr_tscc=0,control_hz=400025000)
        self.assertIsNone(self.feed("DMR",dmr_tscc=4,control_hz=400025000))
    def test_p25_phase(self):
        self.assertIsNone(self.feed("P25 P2",p25_tsbk=999))
        self.assertEqual(self.feed("P25 P2",p25_lcch=3)["evidence"],"p25_lcch")
        self.feed("P25 P1",p25_tsbk=0)
        self.assertEqual(self.feed("P25 P1",p25_tsbk=3)["evidence"],"p25_tsbk")
    def test_repeat_is_not_fresh(self):
        self.feed("P25 P1",p25_tsbk=0)
        self.assertIsNotNone(self.feed("P25 P1",p25_tsbk=2))
        self.now+=8
        self.assertIsNone(self.feed("P25 P1",p25_tsbk=2))
        self.assertIsNone(self.feed("P25 P1",p25_tsbk=3))
        self.assertIsNotNone(self.feed("P25 P1",p25_tsbk=4))
    def test_epoch_and_loss(self):
        self.feed("P25 P1",p25_tsbk=0)
        self.assertIsNotNone(self.feed("P25 P1",p25_tsbk=3,wacn=2))
        self.assertIsNone(self.feed("P25 P1",epoch=2,p25_tsbk=1))
        self.assertNotIn("wacn",self.e.network)
        self.e.consume({},None)
        self.assertIsNone(self.e.snapshot())
    def test_tetra(self):
        self.assertIsNone(self.feed("TETRA",tetra_main=4))
        self.assertIsNotNone(self.feed("TETRA",tetra_main=6,control_hz=400000000,mcc=724))
        self.assertIsNone(self.feed("TETRA",tetra_main=7,control_hz=400025000))
    def test_missing_and_privacy(self):
        self.feed("DMR",dmr_signal=0)
        c=self.feed("DMR",dmr_signal=2,color_code=0,site=True,source=123,lat=12,keys="secret")
        self.assertEqual(c["network"],{"color_code":0})
        self.assertIsNone(self.feed("DMR",dmr_signal=True))
    def test_counter_reset(self):
        self.feed("DMR",dmr_signal=0)
        self.assertIsNotNone(self.feed("DMR",dmr_signal=20))
        self.assertIsNone(self.feed("DMR",dmr_signal=2))
