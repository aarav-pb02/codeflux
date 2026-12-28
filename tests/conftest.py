"""Unit/regression runs never call authenticated AI services. Real validation is separate."""
import pytest
from backend.real_providers import ProviderRegistry


@pytest.fixture(autouse=True)
def offline_provider_discovery(monkeypatch):
    async def offline(self, force=False):
        if not self.items:
            self.items = {name: {'id':name,'installed':False,'authenticated':False,'available':False,'functional':False,'status':'unavailable','reason':'Offline test fixture'} for name in ('codex','claude','freebuff','antigravity')}
        return self.list()
    monkeypatch.setattr(ProviderRegistry, 'refresh', offline)
