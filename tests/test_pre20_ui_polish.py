"""Static regressions for the follow-up visual polish; browser QA remains mandatory."""
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]

def read(path):
    return (ROOT / path).read_text(encoding="utf-8")

def test_auth_wordmark_is_transparent_svg_on_both_layouts():
    for layout in ("desktop", "mobile"):
        source = read(f"templates/live/auth-{layout}.html")
        assert 'src="/static/noot/brand/noot-wordmark.svg"' in source
        assert 'brand-521a53c620fa.png' not in source
        assert 'auth-polish.css' in source
    assert 'background:transparent' in read('static/noot/stitch/auth-polish.css')

def test_compact_symbol_is_background_free_and_replaces_monogram():
    doc = ET.parse(ROOT / 'static/noot/brand/noot-collapse-mark.svg')
    assert doc.getroot().tag.endswith('svg')
    assert not any(node.tag.endswith('rect') for node in doc.iter())
    html=read('templates/live/workspace-desktop.html')
    assert 'noot-collapse-mark.svg' in html
    assert '<span class="noot-sidebar-monogram"' not in html
    assert 'id="sidebar-toggle"' in html

def test_sidebar_navigation_remains_accessible():
    html=read('templates/live/workspace-desktop.html')
    for name in ['Dashboard','Income Log','Expense Log','Budgets &amp; Allocations','Targets &amp; Goals','Recurring Bills','Web3 Capital','Analytics &amp; Reports','Financial History','Profile','Settings']:
        assert f'aria-label="{name}"' in html
    css=read('static/noot/stitch/pre20.css')
    assert 'width:80px' in css
    assert '.noot-profile-svg{width:25px;height:25px}' in css
    assert 'justify-content:center' in css

def test_header_profile_and_logout_are_adjacent():
    html=read('templates/live/workspace-desktop.html')
    group=html.split('<div class="noot-header-actions">',1)[1].split('</header>',1)[0]
    assert group.index('class="noot-profile-action"') < group.index('action="{% url \'logout\' %}"')
    assert '{% csrf_token %}' in group

def test_web3_icon_no_longer_purple():
    for layout in ('desktop','mobile'):
        html=read(f'templates/live/workspace-{layout}.html')
        section=html.split('href="/capital/"',1)[1].split('</a>',1)[0]
        assert 'text-secondary' not in section
