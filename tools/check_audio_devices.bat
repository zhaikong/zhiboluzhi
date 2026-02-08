@echo off
echo 检查可用的音频录制设备...
echo.

echo ========================================
echo 1. DirectShow 设备（只能录麦克风）
echo ========================================
"C:\Users\13170\Desktop\直播监控\VoxCap\tools\ffmpeg\bin\ffmpeg.exe" -list_devices true -f dshow -i dummy 2>&1 | findstr audio

echo.
echo ========================================
echo 2. WASAPI 设备（可以录系统音频）
echo ========================================
"C:\Users\13170\Desktop\直播监控\VoxCap\tools\ffmpeg\bin\ffmpeg.exe" -list_devices true -f wasapi -i dummy 2>&1 | findstr /C:"["

pause
