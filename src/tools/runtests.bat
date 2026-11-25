@rem RUNTESTS.BAT - a test run with the tools of the clean-room distribution only: VALIDATE,
@rem VBESHOW /R and VGASHOW /R, each with /V /S, under VGALOG /M /XL, with a VGAREGS snapshot
@rem before each tool and at the end. Files left in the current folder: VALIDATE.LOG, VBESHOW.LOG,
@rem VGASHOW.LOG, the .DBG files, VGAREGS.TXT, VGALOG1.BIN (VALIDATE), VGALOG2.BIN (VBESHOW),
@rem VGALOG3.BIN (VGASHOW) and VGALOG.BIN (after the tests). The numbers match the project's full
@rem run (RUNALL.BAT on the dirty side), which writes VGALOG0.BIN for a tool that does not cross.
@rem At the end they are packed with ZIP.EXE (Info-ZIP) into RESULTS\CHIP_NNN.ZIP, one file to
@rem copy back; NNN is one more than the highest number already there for that chip (001 for the
@rem first run), so an earlier run's archive is never overwritten.
@rem RUNTESTS label: the words after RUNTESTS name the card (for example RUNTESTS 764X 2MB 70MHz)
@rem and go to CARD.TXT, which is packed too. The first word is the chip code, 764P, 764X, 765 or
@rem 775, and starts the archive's name (a longer word would not fit DOS's 8.3 names). The label is
@rem required: without it, or with another first word, RUNTESTS stops before any test.
if "%1"=="" goto nolabel
set C=
for %%c in (764p 764P) do if "%1"=="%%c" set C=764p
for %%c in (764x 764X) do if "%1"=="%%c" set C=764x
if "%1"=="765" set C=765
if "%1"=="775" set C=775
if "%C%"=="" goto nochip
if not exist results\nul md results
@rem The highest number in RESULTS for this chip, one digit at a time (IF EXIST takes wildcards and
@rem the last match in a FOR wins), then one is added with the successor table at :succ.
set D1=0
for %%n in (1 2 3 4 5 6 7 8 9) do if exist results\%C%_%%n??.zip set D1=%%n
set D2=0
for %%n in (1 2 3 4 5 6 7 8 9) do if exist results\%C%_%D1%%%n?.zip set D2=%%n
set D3=0
for %%n in (1 2 3 4 5 6 7 8 9) do if exist results\%C%_%D1%%D2%%%n.zip set D3=%%n
set X=%D3%
set R=inc3
goto succ
:inc3
set D3=%X%
if not "%X%"=="0" goto named
set X=%D2%
set R=inc2
goto succ
:inc2
set D2=%X%
if not "%X%"=="0" goto named
set X=%D1%
set R=inc1
goto succ
:inc1
set D1=%X%
if "%D1%%D2%%D3%"=="000" goto full
:named
set Z=results\%C%_%D1%%D2%%D3%.zip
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
zip -q %Z% validate.log vbeshow.log vgashow.log validate.dbg vbeshow.dbg vgashow.dbg
zip -q %Z% vgaregs.txt vgalog.bin vgalog1.bin vgalog2.bin vgalog3.bin
zip -q %Z% card.txt
echo RUNTESTS: the results are in %Z%
echo 
goto end

:succ
goto s%X%
:s0
set X=1
goto %R%
:s1
set X=2
goto %R%
:s2
set X=3
goto %R%
:s3
set X=4
goto %R%
:s4
set X=5
goto %R%
:s5
set X=6
goto %R%
:s6
set X=7
goto %R%
:s7
set X=8
goto %R%
:s8
set X=9
goto %R%
:s9
set X=0
goto %R%

:full
echo RUNTESTS: RESULTS already holds %C%_999.ZIP; move the archives out first.
echo No test was run.
goto end

:nochip
echo RUNTESTS: the first word of the label is the chip code: 764P, 764X, 765 or 775,
echo for example: RUNTESTS 764P early 1MB 50MHz
echo No test was run.
goto end

:nolabel
echo RUNTESTS: name the card first, for example: RUNTESTS 764P early 1MB 50MHz
echo No test was run.
:end
set C=
set D1=
set D2=
set D3=
set X=
set R=
set Z=
