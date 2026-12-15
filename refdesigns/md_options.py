"""Regenerate hft_all_options.md from HFT_all_options.xlsx (recalculated).   python md_options.py"""
import openpyxl
wb = openpyxl.load_workbook('HFT_all_options.xlsx', data_only=True)
COLS = ['Case', 'By', 'Design-criteria grade (A–D)', 'Stiffness ratio K_NS/K_PS', 'C3 utilization in design (worst)',
        'Gravity-only utilization (1.25D+1.5L+1.0S)', 'Utilization at start of fire P0/Cu', 'Max utilization during fire Fmax/Cu',
        'Time of Fmax (min)', 'End of run', 'Governing load combination', 'K_NS (kN/mm)', 'Scenario', 'Storeys', 'Bays', 'Status / notes', 'Why this grade']
def fmt(v, h):
    if v is None: return ''
    if isinstance(v, float):
        return f'{v:.3f}' if h.startswith('Stiffness') else (f'{v:.2f}' if h != 'K_NS (kN/mm)' else f'{v:.2f}')
    return str(v).replace('|', '/').replace('\n', ' ')
out = ['# HFT test matrix: all options', '',
       'Grade: **A** fully meets NBC 2020 + CSA S16-24 / O86:24 / A23.3-24 · **B** C3 over by ≤ 5 % · **C** over 5–15 %, a code requirement not met although strength is fine, or not converged · **D** over by more than 15 %, a code limit exceeded, or not usable. '
       'Project rules flagged in the status (not code prohibitions): braces must be full height; mass timber is braced only by steel bracing or concrete shear walls.', '']
for ws in wb:
    if ws.title == 'Notes': continue
    hdr = [c.value for c in ws[1]]; idx = [hdr.index(h) for h in COLS]
    out += [f'## {ws.title}', '', '| ' + ' | '.join(COLS) + ' |', '|' + '---|' * len(COLS)]
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row[0] and all(v is None for v in row[1:6]):
            out.append(f'| **{row[0]}** |' + ' |' * (len(COLS) - 1)); continue
        if not row[0]: continue
        cells = [fmt(row[i], h) for i, h in zip(idx, COLS)]
        if cells[1] == 'Masoud': cells[0] = f'**{cells[0]}**'
        cells[2] = f'**{cells[2]}**'
        out.append('| ' + ' | '.join(cells) + ' |')
    out.append('')
open('hft_all_options.md', 'w').write('\n'.join(out) + '\n')
print(len(out), 'lines')
