// Included once, by CvGame.cpp.
namespace TurnPhaseTiming
{
	static Sample sample;
	static char output[MAX_PATH];
	static double scale;

	static Sample::Tick now()
	{
		LARGE_INTEGER counter;
		QueryPerformanceCounter(&counter);
		return counter.QuadPart;
	}

	void reset() { sample.active = false; }

	void begin(int turn)
	{
		reset();
		Diagnostics::configure();
		DWORD n = GetEnvironmentVariableA("C2C_FLUID_TIMINGS", output, MAX_PATH);
		LARGE_INTEGER frequency;
		if (n >= MAX_PATH || !n) output[0] = 0;
		if ((output[0] || Diagnostics::active()) && QueryPerformanceFrequency(&frequency))
		{
			scale = 1000.0 / frequency.QuadPart;
			sample.begin(turn, now());
			Diagnostics::begin();
			Diagnostics::event("begin",turn);
		}
	}

	void phase(Phase next)
	{
		if (sample.active && sample.phase != next) {
			sample.change(next, now());
			Diagnostics::event("phase",next);
		}
	}

	void ready()
	{
		if (sample.active) sample.planning = now() - sample.start;
	}

	void firstPreview()
	{
		if (sample.active && sample.preview < 0) sample.preview = now() - sample.start;
	}

	void finish(bool phased)
	{
		// A queued End Turn may have opened the next sample during publication.
		if (!sample.active || sample.phase != PUBLISH) return;
		sample.change(PUBLISH, now());
		reset();
		if (Diagnostics::active())
		{
			for (int i=0;i<COUNT;++i)
				Diagnostics::event("phase.us",i,int(sample.elapsed[i]*scale*1000));
			Diagnostics::event("total.ms",int((sample.previous-sample.start)*scale),
				sample.planning<0?-1:int(sample.planning*scale),sample.preview<0?-1:int(sample.preview*scale),phased);
			Diagnostics::finish(int((sample.previous-sample.start)*scale));
		}
		if (!output[0]) return;
		FILE* file = fopen(output, "a");
		if (!file) return;
		fseek(file, 0, SEEK_END);
		if (ftell(file) == 0)
			fprintf(file, "turn\tphased\tfluid\tplanning_ms\tfirst_preview_ms\ttotal_ms"
				"\tmoves_ms\troutes_ms\tdeals_ms\tteams_ms\tproperties_ms\tmaps_ms\tspawns_ms\tworld_ms"
				"\tactivation_ms\teconomy_ms\tpolicy_ms\tdiplomacy_ms\tfinalize_ms\tunits_ms\ttail_ms\tpublish_ms\n");
		fprintf(file, "%d\t%d\t%d\t%.3f\t%.3f\t%.3f", sample.turn, (int)phased, (int)(sample.planning >= 0),
			sample.planning < 0 ? -1.0 : sample.planning * scale,
			sample.preview < 0 ? -1.0 : sample.preview * scale, (sample.previous - sample.start) * scale);
		for (int i = 0; i < COUNT; ++i) fprintf(file, "\t%.3f", sample.elapsed[i] * scale);
		fprintf(file, "\n");
		fclose(file);
	}
}
