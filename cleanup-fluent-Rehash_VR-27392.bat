echo off
set LOCALHOST=%COMPUTERNAME%
set KILL_CMD="C:\PROGRA~1\ANSYSI~1\ANSYSS~1\v261\fluent/ntbin/win64/winkill.exe"

start "tell.exe" /B "C:\PROGRA~1\ANSYSI~1\ANSYSS~1\v261\fluent\ntbin\win64\tell.exe" Rehash_VR 57187 CLEANUP_EXITING
timeout /t 1
"C:\PROGRA~1\ANSYSI~1\ANSYSS~1\v261\fluent\ntbin\win64\kill.exe" tell.exe
if /i "%LOCALHOST%"=="Rehash_VR" (%KILL_CMD% 28372) 
if /i "%LOCALHOST%"=="Rehash_VR" (%KILL_CMD% 12220) 
if /i "%LOCALHOST%"=="Rehash_VR" (%KILL_CMD% 27392) 
if /i "%LOCALHOST%"=="Rehash_VR" (%KILL_CMD% 19188)
del "C:\AeroForge\cleanup-fluent-Rehash_VR-27392.bat"
