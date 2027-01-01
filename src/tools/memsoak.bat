@echo off
rem MEMSOAK.BAT - the long run of S3TESTS' video memory test under load (tools.md, "Video memory under
rem load"), for a card that is suspected of wrong memory reads or writes. Run it in plain DOS.
rem   MEMSOAK      200 rounds
rem   MEMSOAK n    n rounds, 1 to 9999
rem Esc ends the test, with the result so far. S3TESTS /G vesafn runs the other VBE function tests
rem first, VRAM all banks among them. The results are in MEM.LOG and MEM.DBG, names a RUNTESTS run does
rem not use; the next MEMSOAK writes over them. After a lock-up MEM.LOG ends at the name of the test that
rem ran, and S3TESTS.DBG is not copied. Not run by RUNTESTS.BAT.
if exist MEM.DBG del MEM.DBG
if exist S3TESTS.DBG del S3TESTS.DBG
if "%1"=="" goto normal
S3TESTS /V /S /G vesafn /M %1 > MEM.LOG
goto save
:normal
S3TESTS /V /S /G vesafn /M 200 > MEM.LOG
:save
if exist S3TESTS.DBG copy S3TESTS.DBG MEM.DBG > NUL
echo Done: MEM.LOG and MEM.DBG
