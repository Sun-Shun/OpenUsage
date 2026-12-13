#define UNICODE
#define _UNICODE
#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR args, int show) {
    wchar_t folder[MAX_PATH], command[MAX_PATH * 2 + 64];
    DWORD length = GetModuleFileNameW(NULL, folder, MAX_PATH);
    if (!length || length >= MAX_PATH) return 1;
    *wcsrchr(folder, L'\\') = 0;
    swprintf(command, _countof(command), L"\"%ls\\runtime\\bin\\pythonw.exe\" -E -s \"%ls\\main.py\"", folder, folder);
    STARTUPINFOW startup = { .cb = sizeof(startup) };
    PROCESS_INFORMATION process;
    if (!CreateProcessW(NULL, command, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, folder, &startup, &process)) {
        MessageBoxW(NULL, L"Extract the full OpenUsage ZIP before launching.\n请先完整解压 OpenUsage 压缩包。", L"OpenUsage", MB_ICONERROR);
        return 1;
    }
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    return 0;
}
