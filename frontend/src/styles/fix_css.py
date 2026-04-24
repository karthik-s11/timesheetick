import os

file_path = r'c:\Users\TICKMARKS\Downloads\timetracker-complete\timetracker\frontend\src\styles\index.css'

with open(file_path, 'r', encoding='utf-8') as f:
    lines = f.readlines()

new_lines = []
fixed = False
for i, line in enumerate(lines):
    new_lines.append(line)
    # Target line 978 (index 977) which is box-shadow... and line 979 (index 978) which is /* Top Bar */
    if i == 977 and 'box-shadow: 0 10px 30px rgba(0, 0, 0, 0.15);' in line:
        if i + 1 < len(lines) and '/* Top Bar */' in lines[i+1]:
            new_lines.append('}\n\n')
            fixed = True

if fixed:
    with open(file_path, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)
    print("Successfully fixed index.css")
else:
    print("Could not find the target lines to fix.")
