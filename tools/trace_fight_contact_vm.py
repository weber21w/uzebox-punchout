#!/usr/bin/env python3

PO_MACACTION_NEUTRAL = 0
PO_MACACTION_DODGE_LEFT = 1
PO_MACACTION_DODGE_RIGHT = 2
PO_MACACTION_DUCK = 3
PO_MACACTION_LEFT_BODY = 5
PO_MACACTION_LEFT_HEAD = 7
PO_MACACTION_STAR_PUNCH = 9
PO_MACACTION_HITSTUN = 10
PO_MACACTION_KNOCKDOWN = 11

PO_OPP_FLAG_CAN_BE_HIT = 0x01
PO_OPP_FLAG_CAN_HIT_MAC = 0x02
PO_OPP_FLAG_MAJOR_TELL = 0x04
PO_OPP_FLAG_BODY_OPEN = 0x08
PO_OPP_FLAG_HEAD_OPEN = 0x10
PO_OPP_FLAG_COUNTER_STAR = 0x20

PO_REWARD_HIT_BODY = 0
PO_REWARD_HIT_HEAD = 1
PO_REWARD_HIT_COUNTER = 2
PO_REWARD_HIT_STAR = 3

PO_CONTROL_REASON_MAC_BODY_HIT = 1
PO_CONTROL_REASON_MAC_HEAD_HIT = 2
PO_CONTROL_REASON_MAC_COUNTER_HIT = 3
PO_CONTROL_REASON_MAC_STAR_HIT = 4
PO_CONTROL_REASON_OPPONENT_WHIFF = 5
PO_CONTROL_REASON_OPPONENT_HIT = 6


def classify(name, mac_action, opp_flags, active, matches, connected, avoids, locked, opp_connected, opp_health):
    event = 0
    result = 0
    flags = 0
    hit_kind = PO_REWARD_HIT_BODY
    control = 0

    if (opp_flags & PO_OPP_FLAG_CAN_BE_HIT) and active and matches:
        if opp_health == 0:
            event, result, flags = 4, 7, 0x80
        elif connected:
            event, result, flags = 4, 4, 0x80
        else:
            if mac_action == PO_MACACTION_STAR_PUNCH:
                hit_kind = PO_REWARD_HIT_STAR
                control = PO_CONTROL_REASON_MAC_STAR_HIT
            elif opp_flags & PO_OPP_FLAG_COUNTER_STAR:
                hit_kind = PO_REWARD_HIT_COUNTER
                control = PO_CONTROL_REASON_MAC_COUNTER_HIT
            elif mac_action == PO_MACACTION_LEFT_HEAD:
                hit_kind = PO_REWARD_HIT_HEAD
                control = PO_CONTROL_REASON_MAC_HEAD_HIT
            else:
                hit_kind = PO_REWARD_HIT_BODY
                control = PO_CONTROL_REASON_MAC_BODY_HIT
            flags = 0x01
            if hit_kind == PO_REWARD_HIT_COUNTER:
                flags |= 0x08
            if hit_kind == PO_REWARD_HIT_STAR:
                flags |= 0x10
            event, result = 1, 1
    elif opp_flags & PO_OPP_FLAG_CAN_HIT_MAC:
        if opp_connected:
            event, result, flags = 4, 5, 0x80
        elif avoids:
            event, result, flags = 2, 2, 0x04
            control = PO_CONTROL_REASON_OPPONENT_WHIFF
        elif locked:
            event, result, flags = 4, 6, 0x80
        else:
            event, result, flags = 3, 3, 0x02
            control = PO_CONTROL_REASON_OPPONENT_HIT

    return [name, event, result, flags, hit_kind, control, opp_flags]


def main():
    rows = [
        classify('body_hit', PO_MACACTION_LEFT_BODY, PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN, 1, 1, 0, 0, 0, 0, 96),
        classify('head_hit', PO_MACACTION_LEFT_HEAD, PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_HEAD_OPEN, 1, 1, 0, 0, 0, 0, 96),
        classify('counter_hit', PO_MACACTION_LEFT_HEAD, PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_HEAD_OPEN | PO_OPP_FLAG_COUNTER_STAR, 1, 1, 0, 0, 0, 0, 96),
        classify('star_hit', PO_MACACTION_STAR_PUNCH, PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_HEAD_OPEN, 1, 1, 0, 0, 0, 0, 96),
        classify('already_connected', PO_MACACTION_LEFT_BODY, PO_OPP_FLAG_CAN_BE_HIT | PO_OPP_FLAG_BODY_OPEN, 1, 1, 1, 0, 0, 0, 96),
        classify('opponent_whiff', PO_MACACTION_DODGE_LEFT, PO_OPP_FLAG_CAN_HIT_MAC, 0, 0, 0, 1, 0, 0, 96),
        classify('opponent_hits_mac', PO_MACACTION_NEUTRAL, PO_OPP_FLAG_CAN_HIT_MAC, 0, 0, 0, 0, 0, 0, 96),
        classify('mac_locked', PO_MACACTION_HITSTUN, PO_OPP_FLAG_CAN_HIT_MAC, 0, 0, 0, 0, 1, 0, 96),
    ]
    print('case,event,result,flags,hit_kind,control_reason,opponent_flags')
    for row in rows:
        print('{},{:02X},{:02X},{:02X},{:02X},{:02X},{:02X}'.format(*row))


if __name__ == '__main__':
    main()
