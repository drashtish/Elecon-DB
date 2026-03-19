import pandas as pd
import json

xl = pd.ExcelFile('Hydraulic Data Bank.xlsx')
result = {}
for s in xl.sheet_names:
    df = xl.parse(s)
    result[s] = {
        'rows': len(df),
        'columns': list(df.columns),
        'dtypes': {str(k): str(v) for k, v in df.dtypes.items()},
        'sample_first_row': {str(k): str(v) for k, v in df.iloc[0].to_dict().items()} if len(df) > 0 else {}
    }

with open('excel_analysis.json', 'w') as f:
    json.dump(result, f, indent=2, default=str)

print("Analysis written to excel_analysis.json")
print(f"\nTotal sheets: {len(xl.sheet_names)}")
for s in xl.sheet_names:
    print(f"  {s}: {result[s]['rows']} rows, {len(result[s]['columns'])} cols")
