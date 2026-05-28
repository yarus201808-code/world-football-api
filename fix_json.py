import json
with open('rapidapi_spec.json', encoding='utf-8-sig') as f:
    data = json.load(f)
count = len(data['paths'])
print(f'Valid JSON - {count} paths')
with open('rapidapi_spec.json', 'w', encoding='utf-8') as f:
    json.dump(data, f, indent=2, ensure_ascii=False)
print('Fixed (removed BOM)')
