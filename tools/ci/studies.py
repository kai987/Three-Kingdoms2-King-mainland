"""Reviewed verification inputs for offline studies. Changes to this registry run full CI."""
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Study:
    source: str
    protocol: str
    producers: tuple
    results: str
    checked_tests: tuple
    archive_ref: str
    archive_dir: str
    parent_ref: str
    parent_dir: str
    results_use_parent: bool

    @property
    def frozen(self):
        return {self.protocol, *('tools/economy-balance/' + name for name in self.producers)}

    @property
    def checked(self):
        return {'tools/economy-balance/' + name for name in (self.results, *self.checked_tests)}

    @property
    def documents(self):
        folder = Path(self.protocol).parent
        return {str(folder / name) for name in ('README.md', 'verification.md')}


STUDIES = {
    'wudu': Study(
        source='8aefbb16b08f0e33c46bf8d1f6b1ba474358e9e5', protocol='docs/wudu-grain-v3099/protocol.json',
        producers=('v3099_anchor.py', 'v3099_browser.py', 'v3099_divergence.py', 'v3099_history.py',
                   'v3099_loss.py', 'v3099_run.py'), results='v3099_results.py', checked_tests=('test_v3099_loss.py',),
        archive_ref='5272a3c6d573bd34c4644ba06f39313daad8f57d', archive_dir='validation/v3099',
        parent_ref='a79dd3e775e5b6dc43e33b1cd8b0ca1efd04d921', parent_dir='validation/v3098',
        results_use_parent=True),
    'chibi': Study(
        source='4e125073ab17d83a6a5f9d134c58dc27f5773385', protocol='docs/chibi-army-meals-v30910/protocol.json',
        producers=('v30910_browser.py', 'v30910_history.py', 'v30910_run.py'),
        results='v30910_results.py', checked_tests=(),
        archive_ref='a8d935050de4237f5f24fd1b0c1520daef479b0f', archive_dir='validation/v30910',
        parent_ref='5272a3c6d573bd34c4644ba06f39313daad8f57d', parent_dir='validation/v3099',
        results_use_parent=False),
}
