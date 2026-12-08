import subprocess

def wmic_list(image_name):
    r = subprocess.run(
        ['wmic','process','where',f'name="{image_name}"',
         'get','ProcessId,ParentProcessId,CommandLine,CreationDate','/FORMAT','LIST'],
        capture_output=True, text=True)
    return r.stdout

print('=== fluent.exe ===')
print(wmic_list('fluent.exe'))
print('=== ansys-fluent-mcp.exe ===')
print(wmic_list('ansys-fluent-mcp.exe'))
