"""Which of Masoud's cases each of our designs reproduces ('=') or is derived from ('from')."""
MAP = {
    'M_S01': ('=', 'S0/S1'), 'M_W1': ('=', 'W1'), 'M_W2': ('=', 'W2'), 'M_S1W': ('=', 'S1W'), 'M_S1V': ('=', 'S1V'),
    'M_S1E': ('=', 'S1E'), 'M_E1': ('=', 'E1'), 'M_E2': ('=', 'E2'), 'M_S2': ('=', 'S2'), 'MF6_WPG': ('=', 'S2'),
    'M_S01E': ('from', 'S0/S1, Vancouver'), 'M_S01_10': ('from', 'S0/S1, 10 st'), 'M_S01_11': ('from', 'S0/S1, 11 st'),
    'M_S01_6': ('from', 'S0/S1, 6 st'), 'M_S01_65': ('from', 'S0/S1, 6-5-5-6 m'),
    'M_S1W_65': ('from', 'S1W, 6-5-5-6 m'), 'M_S1W_14': ('from', 'S1W, 14 st'), 'M_S1W_6': ('from', 'S1W, 6 st'), 'M_S1W_G65': ('from', 'S1W, 6.5 m'),
    'M_S1V_G72': ('from', 'S1V, 7.2 m'), 'M_S1V_BF': ('from', 'S1V, braces heated'), 'M_S1V_BFu': ('from', 'S1V, braces heated'),
    'M_S1VE': ('from', 'S1V, Vancouver'), 'M_E1W': ('from', 'E1, Winnipeg'), 'M_E2W': ('from', 'E2, Winnipeg'),
    'MFV_107': ('from', 'S2E'), 'MFP_66': ('from', 'S2 building'), 'MFP_65': ('from', 'S2 building'), 'MFC_66': ('from', 'S2 building'),
    'MFC_65': ('from', 'S2 building'), 'MFU_65': ('from', 'S2 building'), 'MW1_107': ('from', 'S2 building'), 'MW3_107': ('from', 'S2 building'),
    'MFP_G11': ('from', 'S2 building'), 'MFC_G13': ('from', 'S2 building'),
}
import os as _os, re as _re
for _f in (_os.listdir('out') if _os.path.isdir('out') else []):
    _m = _re.match(r'timber_(TA[4V]\w*)\.json$', _f)
    if _m: MAP[_m.group(1)] = ('from', 'T1 building, braced')
    _m = _re.match(r'timber_(T2[RV]_\w*)\.json$', _f)
    if _m: MAP[_m.group(1)] = ('from', 'T2, redesigned')
MAP['M_W2'] = ('=', 'W2')
for _k, _t in (('M_W2_10', '10 st'), ('M_W2_11', '11 st'), ('M_W2_65', '6-5-5-6 m'), ('M_W2_K3', 'diagonals from storey 3'), ('M_W2_K5', 'diagonals from storey 5'),
               ('M_W2_10K2', '10 st, diagonals from storey 2'), ('M_W2_10K3', '10 st, diagonals from storey 3')):
    MAP[_k] = ('from', 'W2, ' + _t)


def label(k):
    m = MAP.get(k)
    if not m: return k
    return f"{k} (Masoud {m[1]})" if m[0] == '=' else f"{k} (from Masoud {m[1]})"

for _k in ('MFC_6555', 'MFC_6555_7', 'MFC_66_7', 'MFC_66_8'):
    MAP[_k] = ('from', 'S2 building')

for _k in ('M_E1W_K3', 'M_E1W_K4', 'M_E1W_K5', 'M_E1W_K3_14', 'M_E1W_K2_65', 'M_E1W_K3_65', 'M_E1W_K3_67', 'M_E1W_K3_68'):
    MAP[_k] = ('from', 'W2/S0, tension-compression diagonals')

import model as _mdl
for _k in [k for k in _mdl.BUILD if k.startswith('M_E1R')]:
    MAP[_k] = ('from', 'W2/S0, full-height reversed diagonals')
