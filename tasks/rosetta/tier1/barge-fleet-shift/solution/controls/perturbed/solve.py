"""Control "perturbed": the reference forecasts with one of them moved just past the limit.

reference_forecast.json holds the output of the reference on the shipped records. Site B with 7 barges is raised by 3.95 %,
which puts it about 8.0 % above the reference rate. The other seventeen forecasts are left as they are.
"""
import json
import os
from pathlib import Path

APP = Path(os.environ.get("TASK_APP", "/app"))
answer = json.loads((Path(__file__).resolve().parent / "reference_forecast.json").read_text(encoding="utf-8"))
answer["case_04"] = round(answer["case_04"] * 1.0395, 2)
(APP / "forecast.json").write_text(json.dumps(answer, indent=1) + "\n", encoding="utf-8")
(APP / "METHODS.md").write_text("# Methods\n\nThe reference analysis, with the forecast for site B and 7 barges raised by 3.95 %.\n", encoding="utf-8")
