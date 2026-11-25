@rem RUNTESTS.BAT - a test run with the tools of the clean-room distribution only: VALIDATE,
@rem VBESHOW /R and VGASHOW /R, each with /V /S, under VGALOG /M /XL, with a VGAREGS snapshot
@rem before each tool and at the end. Files left in the current folder: VALIDATE.LOG, VBESHOW.LOG,
@rem VGASHOW.LOG, the .DBG files, VGAREGS.TXT, VGALOG1.BIN (VALIDATE), VGALOG2.BIN (VBESHOW),
@rem VGALOG3.BIN (VGASHOW) and VGALOG.BIN (after the tests). The numbers match the project's full
@rem run (RUNALL.BAT on the dirty side), which writes VGALOG0.BIN for a tool that does not cross.
@rem At the end they are packed into RESULTS.ZIP with ZIP.EXE (Info-ZIP), one file to copy back.
@rem RUNTESTS label: the words after RUNTESTS name the card (for example RUNTESTS 764X 2MB 70MHz)
@rem and go to CARD.TXT, which is packed too. The label is required: without it RUNTESTS stops
@rem before any test, so no RESULTS.ZIP is made without the card's name in it.
if "%1"=="" goto nolabel
echo %1 %2 %3 %4 %5 %6 %7 %8 %9 > card.txt
vgalog /M /XL
if exist vgaregs.txt del vgaregs.txt
vgaregs before tests
vgaregs before VALIDATE
VALIDATE /V /S > VALIDATE.LOG
vgalog /D
if exist vgalog1.bin del vgalog1.bin
if exist vgalog.bin ren vgalog.bin vgalog1.bin
vgalog /U
vgalog /M /XL
vgaregs before VBESHOW
VBESHOW /R /V /S > VBESHOW.LOG
vgalog /D
if exist vgalog2.bin del vgalog2.bin
if exist vgalog.bin ren vgalog.bin vgalog2.bin
vgalog /U
vgalog /M /XL
vgaregs before VGASHOW
VGASHOW /R /V /S > VGASHOW.LOG
vgalog /D
if exist vgalog3.bin del vgalog3.bin
if exist vgalog.bin ren vgalog.bin vgalog3.bin
vgalog /U
vgalog /M /XL
vgaregs after tests
vgalog /D
vgalog /U
if exist results.zip del results.zip
zip -q results.zip validate.log vbeshow.log vgashow.log validate.dbg vbeshow.dbg vgashow.dbg
zip -q results.zip vgaregs.txt vgalog.bin vgalog1.bin vgalog2.bin vgalog3.bin
zip -q results.zip card.txt

echo 
goto end

:nolabel
echo RUNTESTS: name the card first, for example: RUNTESTS 764-P early 1MB 50MHz
echo No test was run.
:end
