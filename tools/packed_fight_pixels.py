"""Read exact RGB332 pixels from playable indexed or legacy raw rows."""
def pixels(data,address,width=64):
    if data[:4]==b'PFA4':
        address-=32768
        return bytes(data[48+index] for pair in data[address:address+(width+1)//2] for index in (pair>>4,pair&15))[:width]
    return data[address:address+width]
