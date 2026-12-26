/* Shared control block: labels must survive C link-time partitioning. */
.section .bss
.global po_audio_controls
po_audio_controls:
.global ApuPulse1StepLo
ApuPulse1StepLo: .skip 1
.global ApuPulse1StepHi
ApuPulse1StepHi: .skip 1
.global ApuPulse1Amp
ApuPulse1Amp: .skip 1
.global ApuPulse1DutyLimit
ApuPulse1DutyLimit: .skip 1
.global ApuPulse2StepLo
ApuPulse2StepLo: .skip 1
.global ApuPulse2StepHi
ApuPulse2StepHi: .skip 1
.global ApuPulse2Amp
ApuPulse2Amp: .skip 1
.global ApuPulse2DutyLimit
ApuPulse2DutyLimit: .skip 1
.global ApuTriStepLo
ApuTriStepLo: .skip 1
.global ApuTriStepHi
ApuTriStepHi: .skip 1
.global ApuTriAmp
ApuTriAmp: .skip 1
.global ApuNoiseReload8
ApuNoiseReload8: .skip 1
.global ApuNoiseMode
ApuNoiseMode: .skip 1
.global ApuNoiseAmp
ApuNoiseAmp: .skip 1
