"""Logical update boundaries for physical CUEX controller input."""
import json


def read_script(path):
    rows=json.loads(path.read_text())
    assert isinstance(rows,list) and rows,'Input script must contain events'
    previous=0
    for row in rows:
        assert set(row)=={'tick','mask'} and type(row['tick']) is int and type(row['mask']) is int
        assert row['tick']>previous and 0<=row['mask']<=255
        assert row['mask']&48!=48 and row['mask']&192!=192,'Opposite D-pad directions'
        previous=row['tick']
    return rows


def apply_event(probe,events,tick):
    for event in events:
        if event['tick']==tick:
            probe.cmd(f'SET_INPUT 0 {event["mask"]} 10000')
