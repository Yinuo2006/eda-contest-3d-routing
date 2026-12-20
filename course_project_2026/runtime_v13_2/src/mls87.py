import csv
from pathlib import Path
def table(path):
    with Path(path).open(newline='') as f:
        return list(csv.reader(f, delimiter='\t'))
