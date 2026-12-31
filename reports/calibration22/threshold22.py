from wall_fit22 import observations,predict,Path,sys

if __name__=='__main__':
    groups=observations(Path(sys.argv[1]))
    grid=[(*predict(groups,r/10,58,c),r/10,c) for r in range(48,71) for c in range(100,161,2)]
    base=predict(groups,5.3,58.)
    print('ordinary height MAE, vz MAE, rise, cutoff')
    print('base',base)
    print('height',min(grid))
    print('velocity',min(grid,key=lambda x:x[1]))
    print('normalized joint',min(grid,key=lambda x:x[0]/base[0]+x[1]/base[1]))
