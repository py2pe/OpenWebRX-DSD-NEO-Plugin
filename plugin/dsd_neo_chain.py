# SPDX-License-Identifier: GPL-3.0-or-later
"""OpenWebRX+ primary demodulator; independent from DigiHAM and codecserver."""
from csdr.chain.demodulator import (
    BaseDemodulatorChain, FixedIfSampleRateChain, FixedAudioRateChain, MetaProvider, DialFrequencyReceiver, HdStereo,
)
from csdr.module.dsd_neo import DsdNeoModule, P25NeoModule, P25P2NeoModule, NxdnNeoModule, YsfNeoModule, DstarNeoModule, TetraNeoModule, DpmrNeoModule
from pycsdr.modules import FmDemod, DcBlock, Limit, Convert
from pycsdr.types import Format


class DsdNeoDmr(BaseDemodulatorChain, FixedIfSampleRateChain, FixedAudioRateChain, MetaProvider, DialFrequencyReceiver, HdStereo):
    def __init__(self, slots=3):
        self.decoder = DsdNeoModule(slots)
        super().__init__([
            FmDemod(), DcBlock(), Limit(Format.FLOAT),
            Convert(Format.FLOAT, Format.SHORT), self.decoder,
        ])

    def getFixedIfSampleRate(self):
        return 48000

    def getFixedAudioRate(self):
        return 8000

    def setNeoSlotFilter(self, mask):
        self.decoder.setNeoSlotFilter(mask)

    def setMetaWriter(self, writer):
        self.decoder.setMetaWriter(writer)

    def setDialFrequency(self, frequency):
        self.decoder.setDialFrequency(frequency)

    def supportsSquelch(self):
        return False


class DsdNeoP25(BaseDemodulatorChain, FixedIfSampleRateChain, FixedAudioRateChain, MetaProvider, DialFrequencyReceiver):
    neo_fixed_audio = True

    def __init__(self):
        self.decoder = P25NeoModule()
        super().__init__([
            FmDemod(), DcBlock(), Limit(Format.FLOAT),
            Convert(Format.FLOAT, Format.SHORT), self.decoder,
        ])

    def getFixedIfSampleRate(self):
        return 48000

    def getFixedAudioRate(self):
        return 8000

    def setMetaWriter(self, writer):
        self.decoder.setMetaWriter(writer)

    def setDialFrequency(self, frequency):
        self.decoder.setDialFrequency(frequency)

    def supportsSquelch(self):
        return False

class DsdNeoNxdn(DsdNeoP25):
    def __init__(self, rate):
        self.decoder = NxdnNeoModule(rate)
        BaseDemodulatorChain.__init__(self, [
            FmDemod(), DcBlock(), Limit(Format.FLOAT),
            Convert(Format.FLOAT, Format.SHORT), self.decoder,
        ])


class DsdNeoYsf(DsdNeoP25):
    def __init__(self):
        self.decoder = YsfNeoModule()
        BaseDemodulatorChain.__init__(self, [
            FmDemod(), DcBlock(), Limit(Format.FLOAT),
            Convert(Format.FLOAT, Format.SHORT), self.decoder,
        ])


class DsdNeoDstar(DsdNeoP25):
    def __init__(self):
        self.decoder = DstarNeoModule()
        BaseDemodulatorChain.__init__(self, [
            FmDemod(), DcBlock(), Limit(Format.FLOAT),
            Convert(Format.FLOAT, Format.SHORT), self.decoder,
        ])


class DsdNeoDpmr(DsdNeoP25):
    def __init__(self):
        self.decoder = DpmrNeoModule()
        BaseDemodulatorChain.__init__(self, [
            FmDemod(), DcBlock(), Limit(Format.FLOAT),
            Convert(Format.FLOAT, Format.SHORT), self.decoder,
        ])


class DsdNeoP25P2(BaseDemodulatorChain, FixedIfSampleRateChain, FixedAudioRateChain, MetaProvider, DialFrequencyReceiver, HdStereo):
    def __init__(self):
        self.decoder = P25P2NeoModule()
        super().__init__([self.decoder])

    def getFixedIfSampleRate(self):
        return 48000

    def getFixedAudioRate(self):
        return 8000

    def setNeoSlotFilter(self, mask):
        self.decoder.setNeoSlotFilter(mask)

    def setMetaWriter(self, writer):
        self.decoder.setMetaWriter(writer)

    def setDialFrequency(self, frequency):
        self.decoder.setDialFrequency(frequency)

    def supportsSquelch(self):
        return False

class DsdNeoTetra(DsdNeoP25):
    """Direct complex IQ; DSD-NEO performs pi/4-DQPSK demodulation."""
    def __init__(self):
        self.decoder = TetraNeoModule()
        BaseDemodulatorChain.__init__(self, [self.decoder])

    def getFixedIfSampleRate(self):
        return 72000


class DsdNeoDetect(DsdNeoTetra):
    """72 kHz complex IQ; silent 8 kHz mono output, metadata only."""
    def __init__(self):
        from csdr.module.dsd_neo_detect import DetectNeoModule
        self.decoder = DetectNeoModule()
        BaseDemodulatorChain.__init__(self, [self.decoder])
