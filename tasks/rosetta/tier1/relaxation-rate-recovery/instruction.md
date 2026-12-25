A bench instrument monitors a scalar quantity that relaxes toward a fixed set-point. The set-point has already been subtracted, so the recorded deviation fluctuates around zero. Between readings the deviation evolves in continuous time as a mean-reverting diffusion: writing $ x(t) $ for the true deviation at time $ t $,

$$
dx = -\theta\, x\, dt + \sigma\, dW ,
$$

where $ W $ is a standard Wiener process, $ \theta > 0 $ is the relaxation rate (units of inverse time) and $ \sigma > 0 $ is the intensity of the continuous driving fluctuations (signal units per square-root time). The parameters $ \theta $ and $ \sigma $ are constant throughout the record.

The instrument does not observe $ x(t) $ directly. Each reading carries additive readout noise from the acquisition electronics: the value logged at time $ t_i $ is

$$
y_i = x(t_i) + \varepsilon_i ,
$$

with the $ \varepsilon_i $ independent across readings, mean zero, and standard deviation $ \tau > 0 $ (signal units), independent of $ x $. Readings are taken at irregular times: the gaps between successive timestamps vary. Treat the timestamps as exact.

The record is at `/app/data/series.csv`, a comma-separated file with a header row `t,y` and one reading per line, in strictly increasing time order. Column `t` is the timestamp and column `y` is the logged deviation. Times are in a single consistent unit throughout the file.

Recover the three characterizing constants of this instrument and its signal. Write them to `/app/results.json` as a single JSON object with exactly these numeric keys:

- `theta`: the relaxation rate $ \theta $, in inverse time units.
- `sigma`: the driving-noise intensity $ \sigma $, in signal units per square-root time.
- `tau`: the readout-noise standard deviation $ \tau $, in signal units.

Each reported value is compared with the true value used to produce the record, using the absolute relative error $ |\hat p - p| / |p| $ for that parameter. All three are scored.

Also write `/app/METHODS.md` describing how you arrived at the result: the method and model you used, which features of the data support each quantitative claim, any assumptions or approximations and their justification, and the limitations of your estimates. Keep clearly separate anything that is speculative rather than supported by the data. The contents of `/app/METHODS.md` are not scored; identical numbers earn the same result with or without it.

You have 28800 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
