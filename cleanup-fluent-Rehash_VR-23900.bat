echo off
set LOCALHOST=%COMPUTERNAME%
set KILL_CMD="C:\PROGRA~1\ANSYSI~1\ANSYSS~1\v261\fluent/ntbin/win64/winkill.exe"

start "tell.exe" /B "C:\PROGRA~1\ANSYSI~1\ANSYSS~1\v261\fluent\ntbin\win64\tell.exe" Rehash_VR 53223 CLEANUP_EXITING
timeout /t 1
"C:\PROGRA~1\ANSYSI~1\ANSYSS~1\v261\fluent\ntbin\win64\kill.exe" tell.exe
if /i "%LOCALHOST%"=="Rehash_VR" (%KILL_CMD% 4016) 
if /i "%LOCALHOST%"=="Rehash_VR" (%KILL_CMD% 33568) 
if /i "%LOCALHOST%"=="Rehash_VR" (%KILL_CMD% 23900) 
if /i "%LOCALHOST%"=="Rehash_VR" (%KILL_CMD% 37244)
del "C:\AeroForge\cleanup-fluent-Rehash_VR-23900.bat"
