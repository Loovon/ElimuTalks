import importlib
import pkgutil

print("="*60)
print("IMPORT CHECK")
print("="*60)

bad=[]

for mod in pkgutil.walk_packages(["."]):

    name=mod.name.replace("/", ".")

    try:
        importlib.import_module(name)

    except Exception as e:
        bad.append((name,e))

for m,e in bad:
    print(m)
    print(e)
    print("-"*50)

print("\nBroken modules:",len(bad))