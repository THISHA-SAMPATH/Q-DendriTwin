# Copyright 2026 Thisha Sampath
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""reprodiff -- check that reported results still come from the code.

Artifact evaluation asks whether a repository's code runs. It does not ask
whether that code produces the numbers the paper reports, which is the
question a reader has. This tool asks both halves of it:

    verify   re-run each experiment and diff the fresh result against the
             committed one, field by field
    cite     check that figures quoted in documents resolve to a path in a
             committed result file

What it does not do is listed in the README under Non-goals, and the first
entry matters most: this is not tamper-evidence. It detects drift and
mistakes, not a determined author.
"""

from .compare import Comparer, Difference
from .manifest import Citation, Experiment, Manifest, ManifestError

__all__ = [
    "Citation",
    "Comparer",
    "Difference",
    "Experiment",
    "Manifest",
    "ManifestError",
]
__version__ = "0.1.0"
