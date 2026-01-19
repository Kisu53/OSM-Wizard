; === 관리자 권한 실행 ===
if not A_IsAdmin
{
    Run *RunAs "%A_ScriptFullPath%"
    ExitApp
}

SetWorkingDir %A_ScriptDir%
DllCall("SetProcessDPIAware") ; DPI 보정(배율 이슈 줄이기)

CoordMode, Pixel, Screen
CoordMode, Mouse, Screen

; === 설정 ===
imageName := A_ScriptDir . "\button.bmp"  ; 절대경로 권장
tolerance := 100
TargetWinID := ""

; 전체 모니터(가상 화면) 범위
SysGet, VLeft, 76
SysGet, VTop, 77
SysGet, VWidth, 78
SysGet, VHeight, 79
VRight := VLeft + VWidth
VBottom := VTop + VHeight

Gui, +AlwaysOnTop +ToolWindow -Caption
Gui, Color, 000000
Gui, Font, s10 cWhite, Segoe UI
Gui, Add, Text, vStatusText w320 h90, [F2] 키를 눌러`n대상 창을 먼저 선택하세요!
Gui, Show, x0 y0 NoActivate, MacroStatus

Loop
{
    if (TargetWinID = "")
    {
        Sleep, 100
        continue
    }

    ImageSearch, FoundX, FoundY, %VLeft%, %VTop%, %VRight%, %VBottom%, *%tolerance% %imageName%

    if (ErrorLevel = 2)
    {
        GuiControl,, StatusText, ❌ 이미지 로드 실패`n%imageName% 확인 필요
        Sleep, 1500
        continue
    }

    if (ErrorLevel = 0)
    {
        ; 화면좌표 -> 클라이언트좌표 변환
        x := FoundX + 10
        y := FoundY + 10
        VarSetCapacity(pt, 8, 0)
        NumPut(x, pt, 0, "Int")
        NumPut(y, pt, 4, "Int")
        DllCall("ScreenToClient", "Ptr", TargetWinID, "Ptr", &pt)
        RelX := NumGet(pt, 0, "Int")
        RelY := NumGet(pt, 4, "Int")

        GuiControl,, StatusText, ✅ 발견! 클릭 전송`nclient: x%RelX% y%RelY%
        ControlClick, x%RelX% y%RelY%, ahk_id %TargetWinID%,,,, Pos NA
        SoundBeep, 750, 50
        Sleep, 3000
        GuiControl,, StatusText, 감시 중...
    }
    else
    {
        GuiControl,, StatusText, 감시 중...(이미지 찾는 중)`n대상: %TargetWinID%
    }

    Sleep, 1000
}

return

F2::
MouseGetPos,,, winId
TargetWinID := winId
WinGetTitle, title, ahk_id %TargetWinID%
MsgBox, 대상 창 설정됨:`n%title%
GuiControl,, StatusText, 감시 시작!`n대상: %title%
return

F1::ExitApp
