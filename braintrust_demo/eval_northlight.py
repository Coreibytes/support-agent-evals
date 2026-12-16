"""Entry point for `bt eval braintrust_demo/eval_northlight.py` (or `braintrust eval`)."""
from braintrust import Eval

from braintrust_demo import PROJECT
from braintrust_demo.exporter import install_masking
from braintrust_demo.spec import spec

install_masking()
Eval(PROJECT, **spec())
