// What code for Microsoft's C library expects, and MinGW has under another name.
int _fltused = 1;
// Touches each page of a large stack frame.
__asm__(".globl __chkstk\n__chkstk:\n  jmp ___chkstk_ms\n");
