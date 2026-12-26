"""Compact inverse RGB332 and NES palette for the original four-step fade."""
from screen_capture import NES_RGB,rgb_to_uzebox332

def fade_data():
 inverse=bytearray([15]*256)
 # Prefer $00 gray, $20 white and $36 skin where RGB332 collapses two NES colors.
 for n in reversed(range(64)):inverse[rgb_to_uzebox332(NES_RGB[n])]=n
 inverse[0]=15
 return bytes(inverse)+bytes(rgb_to_uzebox332(c) for c in NES_RGB)

