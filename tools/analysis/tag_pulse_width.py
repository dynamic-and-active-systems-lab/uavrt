#!/usr/bin/env python3
"""Pulse width and intervals of one tag in a raw Airspy Mini recording (airspy_rx -t 0, float32 IQ, 3 MS/s).

Mixes the tag down from its offset from the tuned frequency, filters to +-3 kHz, decimates to
10 kS/s, centres on the tag's exact frequency and filters again to +-500 Hz. Then it finds every run
more than 10 dB above the median power and longer than 3 ms, and prints each pulse's time, width at
half power and at a tenth of peak, and its peak over the noise in that band.
Find the offset first from a spectrogram of the recording (for example the strongest pulsed line).

Usage: tag_pulse_width.py <airspy.dat> <offset_hz>
Written 2026-11-29 for the Ponui Day 3 recordings (fieldwork/tags/kiwi-chick-timer-tags.md).
"""
import sys, numpy as np
p = sys.argv[1]; f0 = float(sys.argv[2]); fs = 3e6; D = 300   # -> 10 kS/s
x=np.memmap(p,dtype=np.complex64,mode='r'); N=len(x)//D*D
# mix and decimate with a block FFT filter, in chunks of 1 s
out=[]; ch=3_000_000
for s in range(0,N,ch):
    seg=np.asarray(x[s:min(s+ch,N)],np.complex128); t=np.arange(s,s+len(seg))/fs
    seg=seg*np.exp(-2j*np.pi*f0*t); S=np.fft.fft(seg); fr=np.fft.fftfreq(len(seg),1/fs)
    S[np.abs(fr)>3000]=0; y=np.fft.ifft(S)[::D]; out.append(y)
y=np.concatenate(out); fsd=fs/D
# refine frequency with FFT of strongest part
e=np.abs(y)**2; Y=np.fft.fftshift(np.fft.fft(y*(e>np.percentile(e,99)))); ff=np.fft.fftshift(np.fft.fftfreq(len(y),1/fsd)); df=ff[np.argmax(np.abs(Y))]
yy=y*np.exp(-2j*np.pi*df*np.arange(len(y))/fsd); Z=np.fft.fft(yy); fr=np.fft.fftfreq(len(yy),1/fsd); Z[np.abs(fr)>500]=0; z=np.fft.ifft(Z); e=np.abs(z)**2
noise=np.median(e); thr=noise*10**(10/10)
on=e>thr; edges=np.flatnonzero(np.diff(on.astype(int)))
print(f"file {p.split('/')[-1]} offset {f0/1e3:.1f}+{df:.1f} Hz, noise {10*np.log10(noise):.1f}")
# pulses: find runs > 3 ms
i=0; starts=[]; 
pk=[];k=0
while k<len(e):
    if on[k]:
        j=k
        while j<len(e) and on[j]: j+=1
        if (j-k)/fsd>0.003:
            seg=e[max(k-200,0):j+200]; m=seg.max(); a=np.flatnonzero(seg>m/2); w=(a[-1]-a[0]+1)/fsd
            a10=np.flatnonzero(seg>m/10); w10=(a10[-1]-a10[0]+1)/fsd
            pk.append((k/fsd, w*1e3, w10*1e3, 10*np.log10(m/noise)))
        k=j
    else: k+=1
for t,w,w10,snr in pk: print(f"  t={t:7.3f}s  width(-3dB)={w:5.1f} ms  width(-10dB)={w10:5.1f} ms  peak/noise={snr:5.1f} dB")
ts=[p_[0] for p_ in pk]; print("  intervals ms:",[round((b-a)*1e3) for a,b in zip(ts,ts[1:])])
