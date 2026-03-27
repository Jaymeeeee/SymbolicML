import os

# 1. 获取当前目录所有 JSON 文件
json_files = [f for f in os.listdir('.') if f.endswith('.json')]
json_files.sort()  # 可按名字排序，保证顺序一致

# 2. 第一步：改成临时名字
for i, old_name in enumerate(json_files, start=1):
    tmp_name = f"tmp_{i}.json"
    os.rename(old_name, tmp_name)

# 3. 第二步：改成正式名字
tmp_files = [f for f in os.listdir('.') if f.startswith('tmp_') and f.endswith('.json')]
tmp_files.sort()  # 保证顺序一致
for i, tmp_name in enumerate(tmp_files, start=1):
    new_name = f"episode{i}.json"
    os.rename(tmp_name, new_name)

print("Done safely.")
