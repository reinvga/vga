@rem RUNTESTS.BAT - a test run with the tools of the clean-room distribution only: VALIDATE,
@rem VBESHOW /R and VGASHOW /R, each with /V /S, under VGALOG /M /XL, with a VGAREGS snapshot
@rem before each tool and at the end. Files left in the current folder: VALIDATE.LOG, VBESHOW.LOG,
@rem VGASHOW.LOG, the .DBG files, VGAREGS.TXT, VGALOG1.BIN (VALIDATE), VGALOG2.BIN (VBESHOW),
@rem VGALOG3.BIN (VGASHOW) and VGALOG.BIN (after the tests). The numbers match the project's full
@rem run (RUNALL.BAT on the dirty side), which writes VGALOG0.BIN for a tool that does not cross.
@rem At the end they are packed with ZIP.EXE (Info-ZIP) into a new archive in RESULTS, one file to
@rem copy back, named by NEXTNAME.COM before the tests: the chip code read from the card and one
@rem more than the highest number already there for it (RESULTS\764P_001.ZIP, then 764P_002.ZIP),
@rem so an earlier run's archive is never overwritten. NEXTNAME writes the name to ZIPNAME.BAT.
@rem RUNTESTS label: the words after RUNTESTS name the card (for example RUNTESTS DSP-3364P 2MB 70MHz)
@rem and go to CARD.TXT, which is packed too. The label is required: without it RUNTESTS stops
@rem before any test, so no archive is made without the card's name in it. RUNTESTS also stops
@rem before any test when NEXTNAME finds no name (RESULTS holds the chip's 999).
@rem Echo stays on, so the screen shows each tool as it runs (VGALOG, VGAREGS, the tests, ZIP). The
@rem rest (the IF, CALL, GOTO and SET lines, the file shuffling) starts with @ and is not shown,
@rem and the messages are @echo lines, so each is printed once without its echo command.
@if "%1"=="" goto nolabel
@if not exist results\nul md results
@nextname
@if errorlevel 1 goto noname
@if not exist zipname.bat goto noname
@call zipname
@echo %1 %2 %3 %4 %5 %6 %7 %8 %9 > card.txt
vgalog /M /XL
@if exist vgaregs.txt del vgaregs.txt
vgaregs before tests
vgaregs before VALIDATE
VALIDATE /V /S > VALIDATE.LOG
vgalog /D
@if exist vgalog1.bin del vgalog1.bin
@if exist vgalog.bin ren vgalog.bin vgalog1.bin
vgalog /U
vgalog /M /XL
vgaregs before VBESHOW
VBESHOW /R /V /S > VBESHOW.LOG
vgalog /D
@if exist vgalog2.bin del vgalog2.bin
@if exist vgalog.bin ren vgalog.bin vgalog2.bin
vgalog /U
vgalog /M /XL
vgaregs before VGASHOW
VGASHOW /R /V /S > VGASHOW.LOG
vgalog /D
@if exist vgalog3.bin del vgalog3.bin
@if exist vgalog.bin ren vgalog.bin vgalog3.bin
vgalog /U
vgalog /M /XL
vgaregs after tests
vgalog /D
vgalog /U
zip -q %ZIPNAME% validate.log vbeshow.log vgashow.log validate.dbg vbeshow.dbg vgashow.dbg
zip -q %ZIPNAME% vgaregs.txt vgalog.bin vgalog1.bin vgalog2.bin vgalog3.bin
zip -q %ZIPNAME% card.txt
@echo RUNTESTS: the results are in %ZIPNAME%
@echo 
@goto end

:noname
@echo RUNTESTS: NEXTNAME found no name for the results archive.
@echo No test was run.
@goto end

:nolabel
@echo RUNTESTS: name the card first, for example: RUNTESTS 764-P early 1MB 50MHz
@echo No test was run.
:end
@set ZIPNAME=
