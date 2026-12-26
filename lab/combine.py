"""Merge whole models across checkpoints. No holdout settings are stored."""
from pathlib import Path
import numpy as np
from capture import data,names
import argparse

def merge(tag,base,overrides):
    a=dict(np.load(data/(base+'.npz')))
    for spec in overrides:
        name,src=spec.split('=')
        m=names.index(name)
        other=np.load(data/(src+'.npz'))
        order={1:[m],3:[1,2,5],7:list(range(7))}[len(other['w'])]
        idx=order.index(m)
        for extra in ('coupling','side','parallel','trimDb','detail'):
            if extra in other:
                shape=(7,*other[extra].shape[1:])
                a.setdefault(extra,np.zeros(shape,np.float32))[m]=other[extra][idx]
        for k in ('w','coeff','post','b','curve','shape','hidden','correction','init'):
            a[k][m]=other[k][idx]
        if m==1 and 'dynamic' in other:a['dynamic']=other['dynamic']
        if m==1 and 'strength' in other:a['strength']=other['strength']
        if m==3 and 'cross' in other:a['cross']=other['cross']
    np.savez(data/(tag+'.npz'),**a)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('tag')
    p.add_argument('base')
    p.add_argument('overrides',nargs='*')
    merge(**vars(p.parse_args()))
