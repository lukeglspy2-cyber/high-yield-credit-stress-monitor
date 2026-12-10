from pathlib import Path
import argparse
import pandas as pd
import matplotlib.pyplot as plt
from credit_data import run, ROOT
from macro_charts import chart

def main(end,refresh=False,show=True):
    daily,features,audit,issues=run(end,refresh)
    out=ROOT/'outputs'/'part1'
    specs=[(daily,['HY_OAS','IG_OAS'],'Corporate credit spreads','ICE BofA option-adjusted spreads','bp','credit_spreads','ICE BofA via FRED'),(daily,['BB_OAS','B_OAS','CCC_OAS'],'High-yield spreads by credit rating','ICE BofA option-adjusted spreads','bp','rating_spreads','ICE BofA via FRED'),(features,['CCC_minus_BB','B_minus_BB'],'Credit quality divergence','Same-date OAS differences','bp','quality_divergence','ICE BofA via FRED'),(daily,['Baa_Treasury_proxy'],'Long-run corporate credit proxy','Moody’s Baa yield minus 10-year Treasury | not high-yield OAS','bp','long_history_proxy','Moody’s / Federal Reserve via FRED')]
    for frame,cols,title,sub,unit,filename,source in specs:
        if not all(c in frame and frame[c].notna().any() for c in cols):
            print('Chart skipped (missing inputs):',title); continue
        selected=frame[cols].dropna(how='all')
        fig=chart(selected,title,sub+' | available history',unit,source,out/filename)
        if show: plt.show()
        plt.close(fig)
    print('\nPart 1 outputs:',out)
    if issues: print('PARTIAL DATA: resolve review items before Part 2.')
    else: print('Downloads and parsing completed; manual coverage review remains.')
    return daily,features,audit,issues

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--end',default='2026-12-02');p.add_argument('--refresh',action='store_true');p.add_argument('--no-show',action='store_true');a=p.parse_args(); main(a.end,a.refresh,not a.no_show)
