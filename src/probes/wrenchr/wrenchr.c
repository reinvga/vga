/*
 * WRENCHR.EXE: a probe for the lock-ups of the Trio64V+ cards under Windows 98
 * (issues #532 and #627). Not a tool for general use: README.md.
 *
 * Usage: WRENCHR.EXE [/R 1..10000] [/T] [/P 1..10] [/S]
 *
 * The lock-ups all came at 16 bpp, in the text steps of the function check or
 * in GG5. WRENCHR runs those steps with the step before and the step after, by
 * the functions of the full run, /R rounds in a row (default 200):
 *   640x480x16: mode set; Rectangle, Ellipse, TextOut, ExtTextOut, StretchBlt
 *   800x600x16: mode set; the same five; GG3 and GG5, /P passes each
 * and the next round's mode set comes after GG5, as in the full run. A line
 * "REPEAT round n of m" starts each round, so the log of a run that locked
 * says how many rounds were clean. No fifteen-minute budget, no score, no
 * BASE.TXT; /D, /V and /B are refused. ERRORS counts per step and round.
 *
 * It is WRENCH (src/tools/wrench/bench.c, included below with WRENCH_REPEAT
 * defined) with sp_run_repeat in place of the full run: the log, the switches,
 * the checks and the test steps are WRENCH's.
 *
 * Build: make probes (build/WRENCHR.EXE).
 */
#define WRENCH_REPEAT
#include "../../tools/wrench/bench.c"

/* The text steps of the function check, with the shapes before and the
 * StretchBlt after them. */
static void sp_repeat_text(const SPMode *m)
{
	SPGdi g;
	char name[64], mtext[32];
	sp_mode_text(m, mtext, sizeof mtext);
	snprintf(name, sizeof name, "GDI function check %s", mtext);
	progress(name);
	out("\nGDI function check %s, shapes, text and StretchBlt only\n", mtext);
	if (sp_gdi_begin(&g, m)) {
		sp_gdi_shapes_text(&g);
		sp_gdi_stretchblt(&g, m);
	}
	sp_gdi_end(&g);
}

/* GG5 with GG3 before it, as in sp_gdi_workloads. At 16 bpp GG4 is a SKIP
 * there, so what follows GG5 is the next mode set, as here. */
static void sp_repeat_gg5(const SPMode *m)
{
	SPGdi g;
	out("\nGDI game workloads %dx%dx%d, GG3 and GG5 only (median of %d)\n",
	    m->w, m->h, m->bpp, g_sp_passes);
	if (sp_gdi_begin(&g, m)) {
		SP_REPEAT(sp_gg3(&g, m, -1, 0));
		SP_REPEAT(sp_gg5(&g, m, -1, 0));
	}
	sp_gdi_end(&g);
}

static void sp_run_repeat(void)
{
	static const SPMode small = {640, 480, 16, 0, 0}, large = {800, 600, 16, 0, 0};
	memset(&g_sp_desktop, 0, sizeof g_sp_desktop);
	g_sp_desktop.dmSize = sizeof g_sp_desktop;
	g_sp_have_desktop = EnumDisplaySettingsA(NULL, ENUM_CURRENT_SETTINGS, &g_sp_desktop);
	if (!g_sp_have_desktop)
		out("  WARNING: current desktop mode could not be saved\n");
	while (g_rounds_done < g_rounds) {
		out("\nREPEAT round %d of %d, %.1f s into the run, ERRORS so far %d\n",
		    g_rounds_done + 1, g_rounds, (now_ms() - g_sp_start) / 1000.0, g_errors);
		if (!sp_gdi_set_mode(&small))
			break;
		sp_repeat_text(&small);
		if (!sp_gdi_set_mode(&large))
			break;
		sp_repeat_text(&large);
		sp_repeat_gg5(&large);
		g_rounds_done++;
	}
	sp_restore_desktop();
	out("\nRun time: %.1f s\n", (now_ms() - g_sp_start) / 1000.0);
	out("Unstable readbacks (two reads of one screen differed, not counted in ERRORS): %d\n",
	    g_sp_unstable);
}
