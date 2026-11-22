; version.inc - version numbers shared by all tools; every tool includes it near its top.
;
; VERSION  the base tool version, printed by every tool on its first line of output and in its
;          messages. All tools share it. Change it here, or override it for one build. The Makefile
;          appends the short git hash of HEAD in a clone: a build prints e.g. 1.0.1-a87d7f1da:
;              make VERSION=0.9          (or: nasm -DVERSION="'0.9'" ...)
%ifndef VERSION
%define VERSION '1.0.0'
%endif
