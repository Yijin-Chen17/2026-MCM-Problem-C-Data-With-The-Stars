"""统一应用显示配置；图函数只画数据，辅助元素在数据绘制后处理。"""
from __future__ import annotations

import warnings
import math
import numpy as np
import matplotlib as mpl
import matplotlib.dates as mdates
from matplotlib import ticker
from matplotlib.transforms import offset_copy
from .common import COLORS, need
from .display_schema import (resolve_display,default_display,validate_legacy,axis_roles)


def series_color(cfg,index=0,key=None):
    d=cfg['display']
    colors=d.get('colors',cfg.get('style',{}).get('colors',COLORS))
    override=d.get('series',{}).get(key,{}) if key else {}
    return override.get('color',colors[index%len(colors)])


def line_style(cfg,index=0,key=None):
    """返回plot/step可直接使用的参数；标记间隔不会减少曲线数据。"""
    d=cfg['display']; line=d['line']; marker=d.get('markers',{})
    styles=['-','--','-.',':']; markers=['o','s','^','D','v','P','X','<']
    # 默认用多种线型/标记辅助灰度辨识；显式统一样式时尊重用户值。
    explicit=cfg.get('_display_explicit',cfg.get('display',{}))
    base_style=line['linestyle']
    if 'linestyle' not in explicit.get('line',{}) and base_style=='-': base_style=styles[index%len(styles)]
    shape=marker.get('marker','o')
    if 'marker' not in explicit.get('markers',{}) and shape=='o': shape=markers[index%len(markers)]
    result=dict(color=series_color(cfg,index,key),linewidth=line['linewidth'],
                linestyle=base_style if line['enabled'] else 'None',alpha=line['alpha'],
                marker=shape if marker.get('enabled',False) else None,
                markersize=marker.get('size',5),markeredgecolor=marker.get('edgecolor','none'),
                markeredgewidth=marker.get('edgewidth',0))
    result.update(d.get('series',{}).get(key,{}) if key else {})
    if not line['enabled']: result['linestyle']='None'
    if not marker.get('enabled',False): result['marker']=None
    if marker.get('enabled',False): result['markevery']=marker.get('every',1)
    return result


def point_style(cfg,index=0):
    p=cfg['display']['points']
    return dict(s=p.get('area',30),marker=p['marker'],alpha=p['alpha'],color=series_color(cfg,index),
                edgecolors=p['edgecolor'],linewidths=p['edgewidth'])


def get_colormap(cfg):
    c=cfg['display']['colormap']; cmap=mpl.colormaps[c['name']]
    return cmap.reversed() if c['reverse'] else cmap


def _number_format(spec):
    return ticker.FuncFormatter(lambda value,pos:format(value,spec))


def _apply_axes(ax,cfg):
    d=cfg['display']; settings=d.get('axes',{}); roles=axis_roles(cfg)
    for name,role in roles.items():
        values=settings[name]; axis=getattr(ax,name+'axis')
        axis.label.set_fontsize(values['label_size'])
        axis.labelpad=values['label_pad']
        if values.get('margin') is not None:
            need(values['margin']>=0,f'axes.{name}.margin 不能小于0。')
            getattr(ax,'set_'+name+'margin')(values['margin'])
            ax.autoscale_view()
        limits=values.get('limits')
        if limits is not None:
            if role=='date':
                import pandas as pd
                limits=mdates.date2num(pd.to_datetime(limits).to_pydatetime())
            getattr(ax,'set_'+name+'lim')(limits)
        ticks=values.get('ticks')
        if ticks is not None:
            if role=='date':
                import pandas as pd
                try:ticks=mdates.date2num(pd.to_datetime(ticks,errors='raise').to_pydatetime())
                except Exception as exc:raise ValueError(f'axes.{name}.ticks 包含无效日期。') from exc
            getattr(ax,'set_'+name+'ticks')(ticks)
        if values.get('step') is not None:
            lo,hi=getattr(ax,'get_'+name+'lim')()
            need(abs(hi-lo)/values['step']<=1000,f'axes.{name}.step 太小，会生成超过1000个刻度。')
            axis.set_major_locator(ticker.MultipleLocator(values['step']))
        if values.get('format') is not None: axis.set_major_formatter(_number_format(values['format']))
        if values.get('scientific') is not None:
            fmt=ticker.ScalarFormatter(useOffset=False,useMathText=False)
            fmt.set_scientific(values['scientific'])
            if values['scientific']:fmt.set_powerlimits((0,0))
            axis.set_major_formatter(fmt)
        if role=='date':
            if values.get('date_interval') is not None:axis.set_major_locator(mdates.DayLocator(interval=values['date_interval']))
            if values.get('date_format') is not None:axis.set_major_formatter(mdates.DateFormatter(values['date_format']))
        if values.get('tick_labels') is not None:
            labels=values['tick_labels']; locations=getattr(ax,'get_'+name+'ticks')()
            need(len(labels)==len(locations),f'axes.{name}.tick_labels 数量应为{len(locations)}。')
            getattr(ax,'set_'+name+'ticks')(locations,labels)
        ax.tick_params(axis=name,labelsize=values['tick_size'],pad=values['tick_pad'])
        for label in getattr(ax,'get_'+name+'ticklabels')():
            label.set_rotation(values['rotation'])
            label.set_rotation_mode('anchor')
            if values['rotation'] and name=='x':label.set_ha('right')
        axis.get_offset_text().set_fontsize(values['tick_size'])
    for side,value in settings.get('spines',{}).items():
        if side=='width':
            for spine in ax.spines.values():spine.set_linewidth(value)
        else: ax.spines[side].set_visible(value)
    if 'equal' in settings:ax.set_aspect('equal' if settings['equal'] else 'auto',adjustable='box')
    if cfg['kind']=='prediction' and d.get('identity_line',{}).get('enabled'):
        need(np.allclose(ax.get_xlim(),ax.get_ylim()),'预测等值比较的横纵范围必须一致；请同时设置相同limits。')


def _apply_grid(ax,cfg):
    d=cfg['display']; roles=axis_roles(cfg)
    if 'grid' not in d:return
    # 显式先关闭两个方向；防止函数或rcParams留下网格，保证false实际生效。
    ax.grid(False,which='both',axis='both')
    ax.set_axisbelow(True)
    for orientation,axis in [('horizontal','y'),('vertical','x')]:
        item=d['grid'][orientation]
        if item['enabled']:
            ax.grid(True,axis=axis,which='major',color=item['color'],alpha=item['alpha'],
                    linestyle=item['linestyle'],linewidth=item['linewidth'])
    minor=d['grid']['minor']
    if minor['enabled']:
        for axis,role in roles.items():
            if role=='numeric':
                scale=getattr(ax,'get_'+axis+'scale')()
                if scale=='linear':getattr(ax,axis+'axis').set_minor_locator(ticker.AutoMinorLocator())
                ax.grid(True,axis=axis,which='minor',color=minor['color'],alpha=minor['alpha'],
                        linestyle=minor['linestyle'],linewidth=minor['linewidth'])


def _apply_references(ax,cfg):
    import pandas as pd
    bounds={'x':ax.get_xlim(),'y':ax.get_ylim()}
    roles=axis_roles(cfg)
    for direction,refs in cfg['display'].get('reference_lines',{}).items():
        axis='y' if direction=='horizontal' else 'x'
        for index,item in enumerate(refs):
            if not item['enabled']:continue
            value=item['value']
            if roles.get(axis)=='date':value=mdates.date2num(pd.to_datetime(value).to_pydatetime())
            lo,hi=sorted(bounds[axis])
            if not(lo<=value<=hi):
                warnings.warn(f'参考线 {item["label"] or item["value"]} 超出{axis}轴范围；保留数据范围不自动扩展。',UserWarning,stacklevel=2)
            style={key:item[key] for key in ['color','linestyle','linewidth','label']}
            artist=ax.axhline(value,**style) if direction=='horizontal' else ax.axvline(value,**style)
            artist.set_gid(f'reference-{direction}-{index}')
    # axhline/axvline可能触发自动缩放，恢复数据绘制后确定的范围。
    ax.set_xlim(bounds['x']);ax.set_ylim(bounds['y'])


def _legend_kwargs(values):
    positions={'outside_top':dict(loc='lower center',bbox_to_anchor=(.5,1.02)),
               'outside_right':dict(loc='center left',bbox_to_anchor=(1.02,.5))}
    result=positions.get(values['position'],dict(loc=values['position'])).copy()
    result.update(ncol=values['columns'],fontsize=values['font_size'],title=values['title'] or None,
                  labelspacing=values['label_spacing'],columnspacing=values['column_spacing'],
                  handletextpad=values['handletextpad'],frameon=values['border'],
                  borderaxespad=values['pad'],framealpha=values['frame_alpha'])
    return result


def _apply_legend(fig,ax,cfg):
    values=cfg['display'].get('legend')
    if values is None:return
    size=getattr(ax,'_mcm_size_legend',None)
    old=ax.get_legend()
    if old is not None and old is not size:old.remove()
    if not values['enabled']:
        if size is not None and size not in ax.artists:ax.add_artist(size)
        return
    handles,labels=getattr(ax,'_mcm_legend_handles',ax.get_legend_handles_labels())
    if not handles:return
    values=values.copy()
    explicit=cfg.get('_display_explicit',{})
    if values['position']=='outside_top' and 'columns' not in explicit.get('legend',{}):values['columns']=min(3,len(handles))
    if size is not None and size not in ax.artists:ax.add_artist(size)
    legend=ax.legend(handles,labels,**_legend_kwargs(values))
    if legend.get_title():legend.get_title().set_fontsize(values['font_size'])
    # 两个顶部外置图例使用物理间距；不按轴高猜测，以适配多个分组行。
    size_cfg=cfg['display'].get('size_legend',{})
    if size is not None and values['position']=='outside_top' and size_cfg.get('position')=='outside_top':
        fig.canvas.draw()
        points=legend.get_window_extent(fig.canvas.get_renderer()).height/fig.dpi*72+5
        transform=offset_copy(ax.transAxes,fig=fig,y=points,units='points')
        size.set_bbox_to_anchor((.5,1.02),transform=transform)
        size.set_in_layout(True)
    if cfg['kind']=='radar' and values['position']=='outside_top':
        legend.set_bbox_to_anchor((.5,1.24),transform=ax.transAxes)


def _apply_colorbar(fig,ax,cfg):
    values=cfg['display'].get('colorbar')
    if values is None or not values['enabled']:return
    mappable=getattr(ax,'_mcm_mappable',None)
    need(mappable is not None,'此图已启用颜色条，但绘图函数未提供连续颜色映射。')
    args=dict(ax=ax,orientation=values['orientation'],location=values['position'],
              shrink=values['shrink'],fraction=values['fraction'],pad=values['pad'])
    if values['ticks'] is not None:args['ticks']=values['ticks']
    if values['format'] is not None:args['format']=_number_format(values['format'])
    cb=fig.colorbar(mappable,**args)
    cb.set_label(values['label'],fontsize=values['font_size'])
    cb.ax.tick_params(labelsize=values['font_size'])
    cb.ax.yaxis.get_offset_text().set_fontsize(values['font_size'])
    cb.ax.xaxis.get_offset_text().set_fontsize(values['font_size'])
    ax._mcm_colorbar=cb


def apply_display(fig,ax,cfg):
    """数据画完后统一应用；不计算统计量、不改变观测值。"""
    if cfg['kind'] not in {'network','donut','radar'}:
        for key in ['x','y','z']:
            if key in cfg.get('labels',{}):getattr(ax,'set_'+key+'label')(cfg['labels'][key])
        _apply_axes(ax,cfg)
        _apply_grid(ax,cfg)
        _apply_references(ax,cfg)
    style=cfg.get('style',{})
    title=cfg.get('labels',{}).get('title','')
    ax.set_title(title if style.get('title_enabled',False) else '',fontsize=style.get('title_size',style.get('font_size',12)),pad=10)
    _apply_colorbar(fig,ax,cfg)
    _apply_legend(fig,ax,cfg)
