"""Credit project adaptation of the established personal chart palette."""
from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

PALETTE=['#103B49','#244D80','#168578','#C58A38','#75569B','#C94D4D']
INK='#182C3A'; MUTED='#617486'

def chart(frame,title,subtitle,ylabel,source,filename):
    with plt.rc_context({'font.family':'DejaVu Sans','font.size':11,'figure.facecolor':'white','axes.facecolor':'white','axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.edgecolor':'#D3DAE0','xtick.color':MUTED,'ytick.color':MUTED,'axes.labelcolor':MUTED}):
        fig,ax=plt.subplots(figsize=(11,5.5))
        fig.subplots_adjust(left=.10,right=.97,top=.78,bottom=.24)
        for i,col in enumerate(frame.columns):
            s=frame[col].dropna()
            if not s.empty: ax.plot(s.index,s,label=col,color=PALETTE[i%len(PALETTE)],linewidth=1.7)
        ax.grid(axis='y',color='#DDE3E8',linewidth=.8); ax.set_axisbelow(True)
        ax.set_ylabel(ylabel)
        loc=mdates.AutoDateLocator(minticks=4,maxticks=8); ax.xaxis.set_major_locator(loc); ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc))
        if len(frame.columns)>1: ax.legend(loc='upper left',bbox_to_anchor=(0,-.14),ncol=min(4,len(frame.columns)),frameon=False)
        fig.text(.10,.93,title,fontsize=21,fontweight='bold',color=INK)
        fig.text(.10,.865,subtitle,fontsize=10,color=MUTED)
        fig.text(.10,.045,f'Data: {source} | Research and analysis: Luke Gillespie',fontsize=9,color=MUTED)
        path=Path(filename); path.parent.mkdir(parents=True,exist_ok=True)
        for ext in ['.png','.svg']: fig.savefig(path.with_suffix(ext),dpi=300,bbox_inches='tight',facecolor='white')
        return fig
