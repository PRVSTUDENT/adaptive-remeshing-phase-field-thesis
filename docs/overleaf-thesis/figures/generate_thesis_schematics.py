from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
OUT = Path(__file__).resolve().parent
plt.rcParams.update({'font.family':'serif','font.size':10,'pdf.fonttype':42})

def box(ax,y,text,color):
    ax.add_patch(FancyBboxPatch((.07,y-.052),.86,.104,boxstyle='round,pad=.012,rounding_size=.015',facecolor=color,edgecolor='#263746',lw=1))
    ax.text(.5,y,text,ha='center',va='center',fontsize=10)

def save_cycle():
    fig,ax=plt.subplots(figsize=(6.1,6.6)); ax.set(xlim=(0,1),ylim=(0,1)); ax.axis('off')
    stages=[('1  Solve the current mesh at the selected load','#e9f1fb'),('2  Extract accepted damage, history and response','#e9f6ec'),('3  Evaluate the refinement trigger','#fff3df'),('4  Generate or reuse the receiver mesh','#f3eafb'),('5  Transfer damage and history to the receiver','#fbeaf0'),('6  Re-equilibrate at the hold; then advance load','#e6f4f4')]
    ys=[.88,.735,.59,.445,.30,.155]
    for i,((text,color),y) in enumerate(zip(stages,ys)):
        box(ax,y,text,color)
        if i<len(ys)-1: ax.annotate('',xy=(.5,ys[i+1]+.065),xytext=(.5,y-.065),arrowprops={'arrowstyle':'->','lw':1.2})
    ax.text(.5,.015,'Historical workflow: displacement reconstructed during the hold',ha='center',fontsize=9)
    fig.subplots_adjust(left=.02,right=.98,top=.98,bottom=.02); fig.savefig(OUT/'fig_ch4_workflow.pdf'); plt.close(fig)

def save_transfer():
    fig,ax=plt.subplots(figsize=(6.1,4.0)); ax.set(xlim=(0,1),ylim=(0,1)); ax.axis('off')
    boxes=[(.77,'Accepted donor state: nodal damage and material history','#e9f1fb'),(.53,'Receiver mesh: interpolate or map donor fields','#fff3df'),(.29,'Initialize receiver state and hold the boundary displacement','#e6f4f4')]
    for i,(y,text,col) in enumerate(boxes):
        box(ax,y,text,col)
        if i<2: ax.annotate('',xy=(.5,boxes[i+1][0]+.065),xytext=(.5,y-.065),arrowprops={'arrowstyle':'->','lw':1.2})
    ax.text(.5,.075,'Historical mapping methods vary by case; see the text.',ha='center',fontsize=9)
    fig.subplots_adjust(left=.02,right=.98,top=.98,bottom=.02); fig.savefig(OUT/'fig_ch4_state_transfer.pdf'); plt.close(fig)

if __name__=='__main__':
    save_cycle(); save_transfer()
