import pandas as pd

df = pd.read_csv('csv/rebap_cest.csv', sep=';', decimal=',')

for day, group in df.groupby('Datum', sort=False):
    if len(group) != 96:
        print(day, len(group))



