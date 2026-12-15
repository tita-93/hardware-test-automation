"""Kit 4 on your own data. Same as:
    labtestkits capability my_data.csv --column resistance_mohm --usl 50
"""
from labtestkits.kits.capability import read_column, run_capability

values = read_column("my_data.csv", "resistance_mohm")
result = run_capability(values, lsl=None, usl=50.0, target_index=1.33,
                        name="resistance", unit="mohm")
print(result["result"].as_dict())
