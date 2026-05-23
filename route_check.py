from app import app
print('OK')
print(len(list(app.url_map.iter_rules())))
for rule in sorted(app.url_map.iter_rules(), key=str):
    print(rule)
