echo off
set LOCALHOST=%COMPUTERNAME%
set KILL_CMD="C:\PROGRA~1\ANSYSI~1\ANSYSS~1\v261\fluent/ntbin/win64/winkill.exe"

start "tell.exe" /B "C:\PROGRA~1\ANSYSI~1\ANSYSS~1\v261\fluent\ntbin\win64\tell.exe" Rehash_VR 64697 CLEANUP_EXITING
timeout /t 1
"C:\PROGRA~1\ANSYSI~1\ANSYSS~1\v261\fluent\ntbin\win64\kill.exe" tell.exe
if /i "%LOCALHOST%"=="Rehash_VR" (%KILL_CMD% 11968) 
if /i "%LOCALHOST%"=="Rehash_VR" (%KILL_CMD% 15040) 
if /i "%LOCALHOST%"=="Rehash_VR" (%KILL_CMD% 11312) 
if /i "%LOCALHOST%"=="Rehash_VR" (%KILL_CMD% 4784)
del "C:\AeroForge\cleanup-fluent-Rehash_VR-11312.bat"
