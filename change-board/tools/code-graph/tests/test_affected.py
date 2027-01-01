import subprocess
from pathlib import Path

import pytest

from conftest import needs_graphify
from fixture_shop import make_shop, make_single

pytestmark = needs_graphify
O, OT = 'services/order/src/main/java/shop/order/', 'services/order/src/test/java/shop/order/'

@pytest.fixture(scope='module')
def shop(tmp_path_factory):
    from code_graph import affected
    d = tmp_path_factory.mktemp('shop')
    repo = make_shop(d / 'repo')
    graph, src = affected.graph_at(repo, 'HEAD', d / 'work', log=lambda *a: None)
    return affected.Impact(graph, src)

ALWAYS = {'OrderPlacedTest', 'RoundTripTest'}       # the contract tests

def picked(imp, *paths, lines=None, **kw):
    r = imp.select([{'path': p, 'status': 'M', 'lines': lines} for p in paths], **kw)
    return {t.rsplit('/', 1)[-1][:-5]: [w['why'] for w in v] for t, v in r['tests'].items()}, r

def names(imp, *paths, **kw):
    return set(picked(imp, *paths, **kw)[0])

def test_what_counts_as_a_test(shop):
    assert {t.rsplit('/', 1)[-1][:-5] for t in shop.tests} == {'OrderPlacedTest', 'LetterTest', 'StockTest', 'OrderApiTest', 'CheckoutTest', 'LabelsTest',
                                                             'GuideTest', 'RoundTripTest'}

def test_a_test_with_a_mark_of_its_own_is_not_lost(tmp_path):
    """JUnit 3, a mark made here, one nobody knows · a helper named Test* that others use stays a helper"""
    from code_graph.affected import Impact, graph_at
    from fixture_repo import _git
    from fixture_shop import _java
    repo, test = make_single(tmp_path / 'one'), 'org.junit.jupiter.api.Test'
    add = lambda name, body, *imports: _java(repo, '.', 'test', 'one', name, body, imports)
    add('OldTest', 'public class OldTest extends TestCase {\n    public void testSums() {\n        new Sum().of(1);\n    }\n}', 'junit.framework.TestCase')
    add('AllOldTests', 'public class AllOldTests {\n    static Object suite() {\n        return new TestSuite(OldTest.class);\n    }\n}', 'junit.framework.TestSuite')
    add('Checked', '@Test\npublic @interface Checked {\n}', test)
    add('MarkedTest', 'class MarkedTest {\n    @Checked\n    void sums() {\n        new Sum().of(1);\n    }\n}')
    add('StrangeTest', 'class StrangeTest {\n    @SomebodysMark\n    void sums() {\n        new Sum().of(1);\n    }\n}', 'somebody.SomebodysMark')
    add('TestClock', 'class TestClock {\n    int now() {\n        return 1;\n    }\n}')
    add('LateTest', 'class LateTest {\n    @Test\n    void late() {\n        new TestClock().now();\n    }\n}', test)
    _git(repo, 'add', '-A'); _git(repo, 'commit', '-qm', 'marks')
    imp = Impact(*graph_at(repo, 'HEAD', tmp_path / 'work'))
    assert {t.rsplit('/', 1)[-1][:-5] for t in imp.tests} == {'SumTest', 'OtherTest', 'OldTest', 'AllOldTests', 'MarkedTest', 'StrangeTest', 'LateTest'}
    assert {'OldTest', 'MarkedTest', 'StrangeTest'} <= names(imp, 'src/main/java/one/Sum.java') and names(imp, 'src/test/java/one/TestClock.java') == {'LateTest'}

def test_modules_and_who_is_built_from_whom(shop):
    assert shop.carries('libs/promise') == {'libs/promise', 'services/mail', 'services/order'}
    assert shop.carries('libs/testkit') == {'libs/testkit', 'services/mail', 'services/order'}
    assert shop.carries('services/mail') == {'services/mail'}       # order's tests start it, but only some of them
    assert shop.built_from('services/order') == {'services/order', 'libs/promise'}      # mail is only there for the tests

def test_folders_are_written_the_same_way_on_every_system(tmp_path, monkeypatch):
    """Windows joins folders with a backslash; git and the graph write /. The module names must be those of git and the graph"""
    import ntpath, os
    from types import SimpleNamespace
    from code_graph import affected
    from fixture_shop import POM
    from fixture_repo import _w
    _w(tmp_path, 'pom.xml', POM % ('top', '<packaging>pom</packaging><modules><module>libs/base</module><module>./apps/../libs/used</module></modules>'))
    _w(tmp_path, 'libs/base/pom.xml', POM % ('base', ''))
    _w(tmp_path, 'libs/used/pom.xml', POM % ('used', '<parent><groupId>shop</groupId><artifactId>base</artifactId><version>1</version><relativePath>../base</relativePath></parent>'))
    monkeypatch.setattr(affected, 'os', SimpleNamespace(path=SimpleNamespace(join=os.path.join, isfile=os.path.isfile, normpath=ntpath.normpath)))
    assert set(affected.modules(str(tmp_path))) == {'.', 'libs/base', 'libs/used'}

def test_contract_tests_are_found_by_structure(shop):
    assert {t.rsplit('/', 1)[-1][:-5] for t in shop.contract()} == ALWAYS

def test_a_plain_class_reaches_its_users(shop):
    assert names(shop, O + 'Labels.java') == ALWAYS | {'LabelsTest', 'CheckoutTest', 'StockTest', 'OrderApiTest'}

def test_path_tells_why(shop):
    _, r = picked(shop, O + 'Labels.java')
    way = next(w['path'] for t, v in r['tests'].items() if t.endswith('CheckoutTest.java') for w in v if w['why'] == '의존')
    assert [x.rsplit('/', 1)[-1] for x in way] == ['CheckoutTest.java', 'Checkout.java', 'Labels.java']

def test_change_behind_an_injected_interface(shop):
    got, _ = picked(shop, O + 'DiscountRule.java')
    assert '의존' in got['CheckoutTest']                   # Checkout only knows PriceRule

def test_configuration_that_makes_a_bean(shop):
    got, _ = picked(shop, O + 'MeterConfiguration.java')
    assert '의존' in got['StockTest']

def test_controller_nobody_names_is_reached_through_the_door(shop):
    got, r = picked(shop, O + 'OrderController.java')
    assert got['OrderApiTest'][0].startswith('앱의 문으로 들어감')
    assert not r['widened'] and 'LabelsTest' not in got

def test_code_no_test_reaches_widens(shop):
    _, r = picked(shop, 'libs/testkit/src/main/java/shop/testkit/Names.java')
    assert set(r['tests']) == shop.tests
    got, r = picked(shop, 'services/mail/src/main/java/shop/mail/Unused.java')          # new, not in the graph
    assert r['widened'][0]['modules'] == ['services/mail']

def test_sharing_the_context_is_not_the_door(shop):
    assert 'services/order' in shop.context and any(t.endswith('StockTest.java') for t in shop.context['services/order'])
    assert not any(t.endswith('StockTest.java') for t in shop.door['services/order'])

@pytest.mark.parametrize('path, why', [
    ('services/order/src/main/resources/db/migration/V1__orders.sql', 'SQL 이행'),
    ('services/order/src/main/resources/application.yml', '자원 · 설정 파일'),
    ('services/order/pom.xml', '빌드 설정'),
    (O + 'Gone.java', '지웠거나 그래프에 없는 파일')])
def test_what_the_graph_cannot_see_widens_to_the_module(shop, path, why):
    _, r = picked(shop, path)
    assert r['widened'][0]['why'] == why
    assert {t for t in shop.tests if t.startswith('services/order/')} <= set(r['tests'])
    assert not any(t.endswith('LetterTest.java') for t in r['tests'])

@pytest.mark.parametrize('path', ['pom.xml', 'libs/promise/pom.xml', 'libs/testkit/src/main/java/shop/testkit/Names.java'])
def test_shared_things_widen_to_everyone_who_depends_on_them(shop, path):
    _, r = picked(shop, path)
    assert set(r['tests']) == shop.tests

def test_a_pom_others_inherit_import_or_are_listed_by_widens_to_them(shop, tmp_path):
    """a parent, a BOM and a pom in the middle have no tests of their own: without this only the contract tests would be left"""
    import shutil
    from code_graph.affected import Impact
    from fixture_shop import POM, _dep
    src = shutil.copytree(shop.root, tmp_path / 'src')
    listed = lambda *m: '<packaging>pom</packaging><modules>' + ''.join(f'<module>{x}</module>' for x in m) + '</modules>'
    bom = _dep('versions', 'import').replace('</dependency>', '<type>pom</type></dependency>')
    under = lambda name: f'<parent><groupId>shop</groupId><artifactId>{name}</artifactId><version>1</version></parent>'
    for at, text in (('pom.xml', POM % ('shop', listed('libs/promise', 'libs/testkit', 'services', 'services/order', 'build/base', 'build/versions'))),
                     ('services/pom.xml', POM % ('services', listed('mail'))),
                     ('build/base/pom.xml', POM % ('base', '<packaging>pom</packaging>')),
                     ('build/versions/pom.xml', POM % ('versions', '<packaging>pom</packaging>')),
                     ('services/order/pom.xml', POM % ('order', under('base') + f"<dependencies>{_dep('promise')}{_dep('testkit', 'test')}{_dep('mail', 'test')}</dependencies>")),
                     ('libs/promise/pom.xml', POM % ('promise', f'<dependencyManagement><dependencies>{bom}</dependencies></dependencyManagement>'))):
        (src / at).parent.mkdir(parents=True, exist_ok=True)
        (src / at).write_text(text.strip(), encoding='utf-8')
    imp = Impact(Path(shop.root).parent / 'gfy' / 'graphify-out' / 'graph.json', str(src))
    of = lambda *mods: {t for t in imp.tests if t.startswith(mods)}
    got = lambda path: set(imp.select([{'path': path, 'status': 'M', 'lines': None}])['tests']) - set(imp.contract())
    rest = lambda *mods: of(*mods) - set(imp.contract())
    assert rest('services/order/') and got('build/base/pom.xml') == rest('services/order/')          # inherited
    assert got('services/pom.xml') == rest('services/mail/')                                         # listed
    assert got('build/versions/pom.xml') == rest('libs/', 'services/')                               # imported by the library both services are built from
    assert got('services/order/pom.xml') == rest('services/order/')                                  # and nobody else's pom widens further than before

def test_every_way_a_pom_names_another_module(tmp_path):
    from code_graph.affected import modules
    from fixture_shop import POM, _dep
    under = lambda name, path=None: f'<parent><groupId>shop</groupId><artifactId>{name}</artifactId><version>1</version>' + (f'<relativePath>{path}</relativePath>' if path is not None else '') + '</parent>'
    deps = lambda *d: '<dependencies>' + ''.join(d) + '</dependencies>'
    jar = _dep('lib', 'test').replace('</dependency>', '<type>test-jar</type></dependency>')
    names = ('lib', 'kit', 'both', 'given', 'heir', 'grandchild', 'far', 'optional', 'outsider')
    for at, text in (('', POM % ('all', '<modules>' + ''.join(f'<module>{n}</module>' for n in names) + '</modules>' + deps(_dep('kit', 'test')))),
                     ('lib', POM % ('lib', '')), ('kit', POM % ('kit', under('all'))),                 # what every module takes from the root is not itself
                     ('both', POM % ('both', deps(_dep('lib'), jar))),                                # its classes and its test-jar
                     ('given', POM % ('given', deps(_dep('lib', 'provided')))),
                     ('base', POM % ('base', deps(_dep('lib')))),                                     # a parent no list names
                     ('heir', POM % ('heir', under('base', '../base/pom.xml'))),
                     ('grandchild', POM % ('grandchild', under('heir', '../heir'))),
                     ('far', POM % ('far', under('all'))),
                     ('optional', POM % ('optional', f'<profiles><profile>{deps(_dep("lib"))}</profile></profiles>')),
                     ('outsider', POM % ('outsider', under('spring-parent', '')))):                   # its parent comes from elsewhere
        (tmp_path / at).mkdir(exist_ok=True)
        (tmp_path / at / 'pom.xml').write_text(text.strip(), encoding='utf-8')
    got = {d: m['deps'] for d, m in modules(str(tmp_path)).items()}
    assert got == {'.': {'kit': 'test'}, 'lib': {}, 'kit': {}, 'both': {'lib': 'compile'}, 'given': {'lib': 'provided'}, 'heir': {'lib': 'compile'},
                   'grandchild': {'lib': 'compile'}, 'far': {'kit': 'test'}, 'optional': {'lib': 'compile'}, 'outsider': {}}

def test_a_library_given_or_inherited_widens_to_who_uses_it(shop, tmp_path):
    """the same shop, where mail is given the promise library and order inherits it: a file of the library the graph cannot follow"""
    import shutil
    from code_graph.affected import Impact
    from fixture_shop import POM, _dep
    src = shutil.copytree(shop.root, tmp_path / 'src')
    (src / 'base').mkdir()
    (src / 'base' / 'pom.xml').write_text((POM % ('base', f"<dependencies>{_dep('promise')}</dependencies>")).strip(), encoding='utf-8')
    order = f"<parent><groupId>shop</groupId><artifactId>base</artifactId><version>1</version><relativePath>../../base</relativePath></parent><dependencies>{_dep('testkit', 'test')}{_dep('mail', 'test')}</dependencies>"
    (src / 'services/order/pom.xml').write_text((POM % ('order', order)).strip(), encoding='utf-8')
    (src / 'services/mail/pom.xml').write_text((POM % ('mail', f"<dependencies>{_dep('promise', 'provided')}{_dep('testkit', 'test')}</dependencies>")).strip(), encoding='utf-8')
    imp = Impact(Path(shop.root).parent / 'gfy' / 'graphify-out' / 'graph.json', str(src))
    assert names(imp, 'libs/promise/src/main/resources/shape.json') == names(shop, 'libs/promise/src/main/resources/shape.json')
    assert {t.rsplit('/', 1)[-1][:-5] for t in imp.contract()} == ALWAYS

def test_shared_library_reaches_both_services(shop):
    assert {'LetterTest', 'OrderPlacedTest', 'RoundTripTest'} <= names(shop, 'libs/promise/src/main/java/shop/promise/OrderPlaced.java')

def test_settings_of_a_service_others_only_test_against(shop):
    got = names(shop, 'services/mail/pom.xml')
    assert got == ALWAYS | {'LetterTest'}                           # RoundTripTest starts it; the rest of order's tests do not

def test_document_only_runs_tests_that_read_it(shop):
    assert 'GuideTest' in names(shop, 'docs/orders.md')
    got, r = picked(shop, 'docs/other.md')
    assert set(got) == ALWAYS and r['unmatched'][0]['file'] == 'docs/other.md'
    _, r = picked(shop, 'db/seed.sql')                               # not a document, but outside every module: told, not widened
    assert not r['widened'] and r['unmatched'][0]['file'] == 'db/seed.sql'

def test_changed_test_runs_itself_only(shop):
    assert names(shop, OT + 'LabelsTest.java') == ALWAYS | {'LabelsTest'}

def test_changed_fixture_runs_what_uses_it(shop):
    assert names(shop, OT + 'StockFixture.java') == ALWAYS | {'StockTest'}

def test_service_scope_is_every_test_of_the_service(shop):
    assert names(shop, O + 'Labels.java', scope='service') == ALWAYS | {'StockTest', 'OrderApiTest', 'CheckoutTest', 'LabelsTest', 'GuideTest'}
    assert names(shop, 'services/mail/src/main/java/shop/mail/Letter.java', scope='service') == ALWAYS | {'LetterTest'}

def test_service_scope_keeps_the_tests_that_start_it_from_elsewhere(tmp_path):
    """a module of tests only, which starts one application: neither a test of the service nor a contract test"""
    from code_graph.affected import Impact, graph_at
    from fixture_repo import _git, _w
    from fixture_shop import POM, _dep, _java
    repo = make_shop(tmp_path / 'repo')
    top = (repo / 'pom.xml').read_text(encoding='utf-8')
    (repo / 'pom.xml').write_text(top.replace('</modules>', '<module>smoke</module></modules>'), encoding='utf-8')
    _w(repo, 'smoke/pom.xml', POM % ('smoke', f"<dependencies>{_dep('order', 'test')}</dependencies>"))
    _java(repo, 'smoke', 'test', 'shop.smoke', 'OrderStartsTest', "class OrderStartsTest {\n    @Test\n    void starts() {\n        SpringApplication.run(OrderApplication.class);\n    }\n}",
          ['org.junit.jupiter.api.Test', 'org.springframework.boot.SpringApplication', 'shop.order.OrderApplication'])
    _git(repo, 'add', '-A'); _git(repo, 'commit', '-qm', 'smoke')
    imp = Impact(*graph_at(repo, 'HEAD', tmp_path / 'work'))
    assert 'OrderStartsTest' not in {t.rsplit('/', 1)[-1][:-5] for t in imp.contract()}
    for scope in ('service', 'graph'):
        assert 'OrderStartsTest' in names(imp, O + 'Labels.java', scope=scope)
        assert 'OrderStartsTest' not in names(imp, 'services/mail/src/main/java/shop/mail/Letter.java', scope=scope)

def test_the_door_through_a_shared_base_class_and_by_address_alone(tmp_path):
    """the class that calls the application lives in the tool only tests use · a module of tests that names no application"""
    from code_graph.affected import Impact, graph_at
    from fixture_repo import _git, _w
    from fixture_shop import POM, _java
    repo, test = make_shop(tmp_path / 'repo'), 'org.junit.jupiter.api.Test'
    top = (repo / 'pom.xml').read_text(encoding='utf-8')
    (repo / 'pom.xml').write_text(top.replace('</modules>', '<module>smoke</module></modules>'), encoding='utf-8')
    _w(repo, 'smoke/pom.xml', POM % ('smoke', ''))
    _java(repo, 'smoke', 'test', 'shop.smoke', 'AddressTest', "class AddressTest {\n    @Test\n    void answers() {\n        HttpClient.newHttpClient();\n    }\n}", [test, 'java.net.http.HttpClient'])
    _java(repo, 'libs/testkit', 'main', 'shop.testkit', 'WebBase', """
        @SpringBootTest
        public abstract class WebBase {
            @Autowired
            protected MockMvcTester mvc;

            protected MvcTestResult get(String path) {
                return mvc.get().uri(path).exchange();
            }
        }""", ['org.springframework.beans.factory.annotation.Autowired', 'org.springframework.boot.test.context.SpringBootTest',
               'org.springframework.test.web.servlet.assertj.MockMvcTester', 'org.springframework.test.web.servlet.assertj.MvcTestResult'])
    _java(repo, 'services/mail', 'test', 'shop.mail', 'MailApiTest', "class MailApiTest extends WebBase {\n    @Test\n    void lists() {\n        get(\"/letters\");\n    }\n}", [test, 'shop.testkit.WebBase'])
    _java(repo, 'services/mail', 'main', 'shop.mail', 'LetterController', "@RestController\nclass LetterController {\n    @GetMapping(\"/letters\")\n    String list() {\n        return \"[]\";\n    }\n}",
          ['org.springframework.web.bind.annotation.GetMapping', 'org.springframework.web.bind.annotation.RestController'])
    _git(repo, 'add', '-A'); _git(repo, 'commit', '-qm', 'more doors')
    imp = Impact(*graph_at(repo, 'HEAD', tmp_path / 'work'))
    mail, order = names(imp, 'services/mail/src/main/java/shop/mail/LetterController.java'), names(imp, O + 'OrderController.java')
    assert {'MailApiTest', 'AddressTest'} <= mail and 'AddressTest' in order and 'MailApiTest' not in order
    assert not {'MailApiTest', 'AddressTest'} & {t.rsplit('/', 1)[-1][:-5] for t in imp.contract()}

def test_the_door_by_other_clients_and_by_an_inherited_field(tmp_path):
    """RestAssured and OkHttp are known by what the file imports · the field of a base class, called without a helper"""
    from code_graph.affected import Impact, graph_at
    from fixture_repo import _git
    from fixture_shop import _java
    repo, o, test, boot = make_shop(tmp_path / 'repo'), 'services/order', 'org.junit.jupiter.api.Test', 'org.springframework.boot.test.context.SpringBootTest'
    _java(repo, o, 'test', 'shop.order', 'AssuredTest', '@SpringBootTest\nclass AssuredTest {\n    @Test\n    void lists() {\n        given().when().get("/orders").then().statusCode(200);\n    }\n}', [test, 'static io.restassured.RestAssured.given', boot])
    _java(repo, o, 'test', 'shop.order', 'OkTest', '@SpringBootTest\nclass OkTest {\n    @Test\n    void lists() throws Exception {\n        new OkHttpClient().newCall(null).execute();\n    }\n}', [test, 'okhttp3.OkHttpClient', boot])
    _java(repo, o, 'test', 'shop.order', 'FieldTest', 'class FieldTest extends AppBase {\n    @Test\n    void lists() {\n        mvc.get().uri("/orders").exchange();\n    }\n}', [test])
    _java(repo, o, 'test', 'shop.order', 'OnlySharesTest', 'class OnlySharesTest extends AppBase {\n    @Test\n    void nothing() {\n    }\n}', [test])
    _git(repo, 'add', '-A'); _git(repo, 'commit', '-qm', 'clients')
    imp = Impact(*graph_at(repo, 'HEAD', tmp_path / 'work'))
    got, _ = picked(imp, O + 'OrderController.java')
    assert {'AssuredTest', 'OkTest', 'FieldTest'} <= set(got) and 'OnlySharesTest' not in got
    assert got['AssuredTest'] == ['앱의 문으로 들어감 — io.restassured'] and got['OkTest'] == ['앱의 문으로 들어감 — okhttp3']

def test_the_door_of_an_application_marked_another_way(tmp_path):
    """a mark made here, started by its main · nothing we know at all: its own tests still count as its door"""
    from code_graph.affected import Impact, graph_at
    from fixture_repo import _git, _w
    from fixture_shop import POM, _java
    repo, test, boot = make_shop(tmp_path / 'repo'), 'org.junit.jupiter.api.Test', 'org.springframework.boot'
    top = (repo / 'pom.xml').read_text(encoding='utf-8')
    (repo / 'pom.xml').write_text(top.replace('</modules>', '<module>services/pay</module><module>services/odd</module></modules>'), encoding='utf-8')
    for m, name, body, imports in (('pay', 'PayMain', '@OurApplication\npublic class PayMain {\n    public static void main(String[] args) {\n        SpringApplication.run(PayMain.class, args);\n    }\n}', [f'{boot}.SpringApplication']),
                                   ('odd', 'OddMain', 'public class OddMain {\n    public static void main(String[] args) {\n        OwnServer.start();\n    }\n}', ['somebody.OwnServer'])):
        s, n = f'services/{m}', m.title()
        _w(repo, f'{s}/pom.xml', POM % (m, ''))
        _java(repo, s, 'main', f'shop.{m}', name, body, imports)
        _java(repo, s, 'main', f'shop.{m}', 'Small', 'public class Small {\n}')
        _java(repo, s, 'test', f'shop.{m}', f'{n}SmallTest', f'class {n}SmallTest {{\n    @Test\n    void small() {{\n        new Small();\n    }}\n}}', [test])
        _java(repo, s, 'test', f'shop.{m}', f'{n}ApiTest', f'class {n}ApiTest {{\n    @Test\n    void asks() {{\n        HttpClient.newHttpClient();\n    }}\n}}', [test, 'java.net.http.HttpClient'])
    _git(repo, 'add', '-A'); _git(repo, 'commit', '-qm', 'two more')
    imp = Impact(*graph_at(repo, 'HEAD', tmp_path / 'work'))
    assert {'PaySmallTest', 'PayApiTest'} <= names(imp, 'services/pay/src/main/java/shop/pay/Small.java')
    assert {'OddSmallTest', 'OddApiTest'} <= names(imp, 'services/odd/src/main/java/shop/odd/Small.java')
    assert 'PayApiTest' not in names(imp, 'services/mail/src/main/java/shop/mail/Letter.java')           # it belongs to an application we know

@pytest.mark.parametrize('mark', ['', '@EnableAutoConfiguration\n'])
def test_a_library_that_starts_applications_is_not_one(tmp_path, mark):
    """a helper the services run with: its change is a change of every service, its tests are a promise, and it hides nobody's door"""
    from code_graph.affected import Impact, graph_at
    from fixture_repo import _git, _w
    from fixture_shop import POM, _dep, _java
    repo, test = make_shop(tmp_path / 'repo'), 'org.junit.jupiter.api.Test'
    top = (repo / 'pom.xml').read_text(encoding='utf-8')
    (repo / 'pom.xml').write_text(top.replace('</modules>', '<module>libs/run</module><module>services/pay</module></modules>'), encoding='utf-8')
    for s in ('mail', 'order'):
        f = repo / f'services/{s}/pom.xml'
        f.write_text(f.read_text(encoding='utf-8').replace('<dependencies>', '<dependencies>' + _dep('run')), encoding='utf-8')
    _w(repo, 'libs/run/pom.xml', POM % ('run', ''))
    _w(repo, 'services/pay/pom.xml', POM % ('pay', f"<dependencies>{_dep('run')}</dependencies>"))
    _java(repo, 'libs/run', 'main', 'shop.run', 'Runner', mark + 'public class Runner {\n    public static Object start(Class<?> c) {\n        return SpringApplication.run(c);\n    }\n}',
          ['org.springframework.boot.SpringApplication', 'org.springframework.boot.autoconfigure.EnableAutoConfiguration'][:2 if mark else 1])
    _java(repo, 'libs/run', 'test', 'shop.run', 'RunnerTest', 'class RunnerTest {\n    @Test\n    void starts() {\n        Runner.start(null);\n    }\n}', [test])
    _java(repo, 'services/pay', 'main', 'shop.pay', 'PayMain', '@OurApplication\npublic class PayMain {\n    public static void main(String[] args) {\n        Runner.start(PayMain.class);\n    }\n}', ['shop.run.Runner'])
    _java(repo, 'services/pay', 'main', 'shop.pay', 'Small', 'public class Small {\n}')
    _java(repo, 'services/pay', 'test', 'shop.pay', 'SmallTest', 'class SmallTest {\n    @Test\n    void small() {\n        new Small();\n    }\n}', [test])
    _java(repo, 'services/pay', 'test', 'shop.pay', 'PayApiTest', 'class PayApiTest {\n    @Test\n    void asks() {\n        Runner.start(PayMain.class);\n        HttpClient.newHttpClient();\n    }\n}', [test, 'shop.run.Runner', 'java.net.http.HttpClient'])
    _java(repo, 'services/order', 'test', 'shop.order', 'RunTest', 'class RunTest {\n    @Test\n    void starts() {\n        Runner.start(OrderApplication.class);\n        HttpClient.newHttpClient();\n    }\n}', [test, 'shop.run.Runner', 'java.net.http.HttpClient'])
    _git(repo, 'add', '-A'); _git(repo, 'commit', '-qm', 'a runner')
    imp, run = Impact(*graph_at(repo, 'HEAD', tmp_path / 'work')), 'libs/run/src/main/java/shop/run/Runner.java'
    assert {'LabelsTest', 'LetterTest', 'SmallTest', 'PayApiTest', 'RunnerTest'} <= names(imp, run, scope='service')
    assert {t.rsplit('/', 1)[-1][:-5] for t in imp.contract()} == ALWAYS | {'RunnerTest'}
    assert {'SmallTest', 'PayApiTest'} <= names(imp, 'services/pay/src/main/java/shop/pay/Small.java')
    assert 'RunTest' in names(imp, O + 'OrderController.java')

@pytest.mark.parametrize('scope', ['test', None])
def test_an_application_known_by_its_main_that_others_only_test_against(tmp_path, scope):
    from code_graph.affected import Impact, graph_at
    from fixture_repo import _git, _w
    from fixture_shop import POM, _dep, _java
    repo, test, run = make_shop(tmp_path / 'repo'), 'org.junit.jupiter.api.Test', 'org.springframework.boot.SpringApplication'
    top = (repo / 'pom.xml').read_text(encoding='utf-8')
    (repo / 'pom.xml').write_text(top.replace('</modules>', '<module>services/pay</module><module>smoke</module></modules>'), encoding='utf-8')
    _w(repo, 'services/pay/pom.xml', POM % ('pay', ''))
    _w(repo, 'smoke/pom.xml', POM % ('smoke', f"<dependencies>{_dep('pay', scope)}{_dep('order', scope)}{_dep('mail', scope)}</dependencies>"))
    _java(repo, 'services/pay', 'main', 'shop.pay', 'PayMain', '@OurApplication\npublic class PayMain {\n    public static void main(String[] args) {\n        SpringApplication.run(PayMain.class, args);\n    }\n}', [run])
    _java(repo, 'services/pay', 'main', 'shop.pay', 'Small', 'public class Small {\n}')
    start = lambda *apps: ''.join(f'        SpringApplication.run({x}.class);\n' for x in apps)
    for name, apps in (('PayStartsTest', ['PayMain']), ('BothTest', ['PayMain', 'OrderApplication']), ('KnownTest', ['MailApplication', 'OrderApplication']), ('PlainTest', [])):
        _java(repo, 'smoke', 'test', 'shop.smoke', name, f'class {name} {{\n    @Test\n    void starts() {{\n{start(*apps)}    }}\n}}',
              [test] + ([run] if apps else []) + [{'PayMain': 'shop.pay.PayMain', 'OrderApplication': 'shop.order.OrderApplication', 'MailApplication': 'shop.mail.MailApplication'}[x] for x in apps])
    _git(repo, 'add', '-A'); _git(repo, 'commit', '-qm', 'pay')
    imp, small = Impact(*graph_at(repo, 'HEAD', tmp_path / 'work')), 'services/pay/src/main/java/shop/pay/Small.java'
    assert {t.rsplit('/', 1)[-1][:-5] for t in imp.contract()} == ALWAYS | {'BothTest', 'KnownTest'}
    assert {'BothTest', 'KnownTest'} <= names(imp, 'docs/other.md')
    for how in ('service', 'graph'):
        got, r = picked(imp, small, scope=how)
        assert 'PayStartsTest' in got and not r['widened']
        assert ('PlainTest' in got) == (how == 'service' and scope is None)        # by service, all of a module that is built from it

def test_a_tool_of_the_test_tool_is_one_too(tmp_path):
    from code_graph.affected import Impact, graph_at
    from fixture_repo import _git, _w
    from fixture_shop import POM, _dep, _java
    repo, test = make_shop(tmp_path / 'repo'), 'org.junit.jupiter.api.Test'
    top = (repo / 'pom.xml').read_text(encoding='utf-8')
    (repo / 'pom.xml').write_text(top.replace('</modules>', '<module>libs/testdb</module></modules>'), encoding='utf-8')
    _w(repo, 'libs/testkit/pom.xml', POM % ('testkit', f"<dependencies>{_dep('testdb')}</dependencies>"))
    _w(repo, 'libs/testdb/pom.xml', POM % ('testdb', ''))
    _w(repo, 'libs/testdb/src/main/resources/seed.sql', 'insert into orders values (1);\n')
    _java(repo, 'libs/testdb', 'main', 'shop.testdb', 'Seeds', 'public class Seeds {\n    public static int one() {\n        return 1;\n    }\n}')
    _java(repo, 'libs/testdb', 'main', 'shop.testdb', 'WebBase', '@SpringBootTest\npublic abstract class WebBase {\n    @Autowired\n    protected MockMvc mvc;\n\n    protected void open(String path) throws Exception {\n        mvc.perform(null);\n    }\n}',
          ['org.springframework.beans.factory.annotation.Autowired', 'org.springframework.boot.test.context.SpringBootTest', 'org.springframework.test.web.servlet.MockMvc'])
    _java(repo, 'services/mail', 'test', 'shop.mail', 'MailApiTest', 'class MailApiTest extends WebBase {\n    @Test\n    void lists() throws Exception {\n        open("/letters");\n    }\n}', [test, 'shop.testdb.WebBase'])
    _git(repo, 'add', '-A'); _git(repo, 'commit', '-qm', 'two layers')
    imp = Impact(*graph_at(repo, 'HEAD', tmp_path / 'work'))
    for path in ('pom.xml', 'src/main/resources/seed.sql', 'src/main/java/shop/testdb/Seeds.java'):
        assert {t.rsplit('/', 1)[-1][:-5] for t in imp.tests} == names(imp, 'libs/testdb/' + path)
    assert 'MailApiTest' in names(imp, 'services/mail/src/main/java/shop/mail/MailApplication.java')

def test_starting_an_application_by_naming_it_in_the_mark(tmp_path):
    """`@SpringBootTest(classes = …)` and nothing else: two of them are a contract test, one from another module belongs to that service"""
    from code_graph.affected import Impact, graph_at
    from fixture_repo import _git, _w
    from fixture_shop import POM, _dep, _java
    repo, marks = make_shop(tmp_path / 'repo'), ['org.junit.jupiter.api.Test', 'org.springframework.boot.test.context.SpringBootTest']
    top = (repo / 'pom.xml').read_text(encoding='utf-8')
    (repo / 'pom.xml').write_text(top.replace('</modules>', '<module>smoke</module></modules>'), encoding='utf-8')
    _w(repo, 'smoke/pom.xml', POM % ('smoke', f"<dependencies>{_dep('order', 'test')}{_dep('mail', 'test')}</dependencies>"))
    body = '@SpringBootTest(classes = %s)\nclass %s {\n    @Test\n    void starts() {\n    }\n}'
    _java(repo, 'smoke', 'test', 'shop.smoke', 'OneTest', body % ('OrderApplication.class', 'OneTest'), marks + ['shop.order.OrderApplication'])
    _java(repo, 'smoke', 'test', 'shop.smoke', 'TwoTest', body % ('{OrderApplication.class, MailApplication.class}', 'TwoTest'), marks + ['shop.order.OrderApplication', 'shop.mail.MailApplication'])
    _git(repo, 'add', '-A'); _git(repo, 'commit', '-qm', 'marks')
    imp = Impact(*graph_at(repo, 'HEAD', tmp_path / 'work'))
    assert {t.rsplit('/', 1)[-1][:-5] for t in imp.contract()} == ALWAYS | {'TwoTest'} and 'TwoTest' in names(imp, 'docs/other.md')
    assert 'OneTest' in names(imp, O + 'Labels.java', scope='service') and 'OneTest' in names(imp, 'services/order/src/main/resources/application.yml')
    assert 'OneTest' not in names(imp, 'services/mail/src/main/java/shop/mail/Letter.java', scope='service')

def test_service_scope_tells_when_nothing_was_picked(tmp_path):
    from code_graph.affected import Impact, graph_at
    from fixture_repo import _git, _w
    from fixture_shop import POM, _java
    repo = make_shop(tmp_path / 'repo')
    top = (repo / 'pom.xml').read_text(encoding='utf-8')
    (repo / 'pom.xml').write_text(top.replace('</modules>', '<module>tools/job</module></modules>'), encoding='utf-8')
    _w(repo, 'tools/job/pom.xml', POM % ('job', ''))
    _java(repo, 'tools/job', 'main', 'shop.job', 'Nightly', 'public class Nightly {\n    public void run() {\n    }\n}')
    _git(repo, 'add', '-A'); _git(repo, 'commit', '-qm', 'job')
    imp, path = Impact(*graph_at(repo, 'HEAD', tmp_path / 'work')), 'tools/job/src/main/java/shop/job/Nightly.java'
    got, r = picked(imp, path, scope='service')
    assert set(got) == ALWAYS and [u['file'] for u in r['unmatched']] == [path]

def test_method_level_is_narrower(shop):
    line = lambda text: next(i for i, l in enumerate(open(f'{shop.root}/{O}Checkout.java', encoding='utf-8').read().split('\n'), 1) if text in l)
    by_method, by_file = names(shop, O + 'Checkout.java', lines=[line('return rule.price')], level='method'), names(shop, O + 'Checkout.java')
    assert 'CheckoutTest' in by_method and 'StockTest' not in by_method and 'StockTest' in by_file
    assert 'CheckoutTest' in names(shop, O + 'Checkout.java', lines=[line('private final PriceRule')], level='method')      # a field: the whole class

def test_maven_arguments_name_only_the_picked_classes(shop):
    from code_graph.affected import maven_args
    r = shop.select([{'path': O + 'Labels.java', 'status': 'M', 'lines': None}])
    args = maven_args(shop, r['tests'])
    assert args[:3] == ['-pl', 'libs/promise,services/order', '-am'] and '-Dsurefire.failIfNoSpecifiedTests=false' in args
    assert 'shop.order.LabelsTest' in args[3] and 'shop.mail.LetterTest' not in args[3]
    assert maven_args(shop, shop.tests) == [] and maven_args(shop, []) is None

def test_changed_lines_from_git(tmp_path):
    from code_graph.affected import changed
    repo = make_shop(tmp_path / 'repo')
    f = repo / O / 'Labels.java'
    f.write_text(f.read_text().replace('return key;', 'return key + 1;'))
    (repo / O / 'Meter.java').unlink()
    git = lambda *a: subprocess.run(['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@example.com', *a], check=True, capture_output=True)
    git('commit', '-qam', 'x')
    got = {c['path'].rsplit('/', 1)[-1]: c for c in changed(repo, 'HEAD~1')}
    assert got['Labels.java']['lines'] == [6] and got['Meter.java']['status'] == 'D'

SPEC = 'specs/001-order/acceptance.md'

def test_changed_requirement_adds_the_tests_that_write_its_number(shop):
    at = lambda text: next(i for i, l in enumerate(open(f'{shop.root}/{SPEC}', encoding='utf-8').read().split('\n'), 1) if text in l)
    got, _ = picked(shop, SPEC, lines=[at("the rule's price")])
    assert set(got) == ALWAYS | {'CheckoutTest'} and got['CheckoutTest'] == ['바뀐 요구사항의 번호가 적힌 시험 — order-total-001-S1']
    assert names(shop, SPEC) == ALWAYS | {'CheckoutTest', 'LabelsTest', 'StockTest'}
    assert names(shop, SPEC, specs='off') == ALWAYS

def test_requirement_links_only_ever_add(shop):
    for path in (O + 'DiscountRule.java', O + 'OrderController.java', SPEC, 'docs/orders.md', 'pom.xml'):
        off, changed, same = (names(shop, path, specs=s) for s in ('off', 'changed', 'same'))
        assert off <= changed <= same
    got, _ = picked(shop, O + 'DiscountRule.java', specs='same')         # reaches CheckoutTest (S1); S2 is of the same requirement
    assert got['LabelsTest'] == ['닿은 시험과 같은 요구사항 — order-total-001-S2'] and 'LabelsTest' not in names(shop, O + 'DiscountRule.java')

def told(imp, *paths, **kw):
    from code_graph.affected import report
    return report(imp, [{'path': p, 'status': 'M', 'lines': None} for p in paths], **kw)

def test_report_has_every_part_of_the_shape(shop):
    r = told(shop, O + 'Meter.java')
    assert r['format'] == 'affected-tests/1' and r['changed'] == [O + 'Meter.java']
    assert r['files'] == [{'file': O + 'Meter.java', 'status': 'M', 'module': 'services/order'}]
    assert {'file': O + 'Stock.java', 'from': O + 'Meter.java', 'hops': 1} in r['code'] and not any('/src/test/' in c['file'] for c in r['code'])
    t = next(t for t in r['tests'] if t['test'] == 'shop.order.StockTest')
    assert t['code'] == 'depends' and t['path'][0] == t['file'] and t['path'][-1] == O + 'Meter.java' and t['hops'] == len(t['path']) - 1
    assert t['numbers'] == ['order-stock-001-S1']
    q = next(q for q in r['specs'] if q['requirement'].startswith('FR-002'))
    assert q['spec'] == SPEC and q['code'] == 'tested' and q['tests'] == ['shop.order.StockTest'] and q['untested'] == ['order-stock-001-S2']
    assert r['tables'] == [{'table': 'orders', 'code': 'named', 'hops': 1, 'by': [O + 'Stock.java'], 'used_by': [O + 'Stock.java'],
                            'defined_in': ['services/order/src/main/resources/db/migration/V1__orders.sql']}]
    assert [t['code'] for t in r['tests']] == sorted((t['code'] for t in r['tests']), key=['changed_test', 'depends', 'door', 'contract'].index)

def test_the_example_other_tools_are_tested_with_is_what_it_answers(shop):
    """collector/tests/test_atlas.py and dashboard/tools/specgraph.test.mjs feed this file to the two readers of the answer.
    When the shape is meant to change: UPDATE_EXAMPLE=1 pytest -k example, then run those two."""
    import json, os
    example = Path(__file__).with_name('affected-tests-1.json')
    r = told(shop, O + 'Labels.java', 'services/mail/pom.xml', 'docs/other.md')
    assert r['widened'] and r['unmatched'] and any(t['also'] for t in r['tests']) and any(t['code'] == 'depends' for t in r['tests'])
    both = next(t for t in r['tests'] if t['also'])                      # what the readers take: paths and texts, nothing nested
    assert all(isinstance(x, str) for x in r['changed'] + both['also']) and both['codes'][0] == both['code'] and len(both['codes']) == 3
    if os.environ.get('UPDATE_EXAMPLE'):
        example.write_text(json.dumps(r, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    assert json.loads(example.read_text(encoding='utf-8')) == r

def test_report_of_a_migration_and_of_a_spec(shop):
    r = told(shop, 'services/order/src/main/resources/db/migration/V1__orders.sql')
    assert r['tables'][0]['code'] == 'changed' and r['tables'][0]['used_by'] == [O + 'Stock.java'] and r['widened'][0]['why'] == 'SQL 이행'
    assert not r['specs']                                            # widened tests do not say which requirement is touched
    r = told(shop, SPEC)
    assert [q['code'] for q in r['specs']] == ['changed', 'changed'] and not r['code']

def test_a_repository_without_numbers_says_so(tmp_path):
    from code_graph.affected_links import Links
    (tmp_path / 'specs').mkdir()
    (tmp_path / 'specs' / 'a.md').write_text('### Requirement: words only\n#### Scenario: words\n- FR-001 is counted from one in every document\n')
    (tmp_path / 'T.java').write_text('class T { String a = "FR-001"; }')
    links = Links(str(tmp_path), {'T.java'}, {'T.java'})
    assert not links.requirements and not links.of_test and not links.uses

def test_command_line(tmp_path, capsys, monkeypatch):
    import json
    from code_graph.affected import main
    monkeypatch.setenv('CODE_GRAPH_HOME', str(tmp_path / 'home'))
    repo = make_shop(tmp_path / 'repo')
    assert main(['--path', str(repo), '--file', O + 'Labels.java']) == 0
    r = json.loads(capsys.readouterr().out)
    assert r['format'] == 'affected-tests/1' and r['all'] == 8 and r['selected'] == 6 and r['maven'][0] == '-pl' and r['seconds']['graph'] >= 0
    assert not (tmp_path / 'home').exists()                 # the shared graph's folder is never touched
    assert main(['--path', str(repo), '--file', 'docs/other.md', '--md']) == 0
    assert '돌릴 시험 2 / 전체 8' in capsys.readouterr().out
    one = ['--path', str(repo), '--file', 'docs/other.md', '--contract', 'shop.mail.LetterTest']
    assert main(one) == 0 and any(t['test'] == 'shop.mail.LetterTest' and t['code'] == 'contract' for t in json.loads(capsys.readouterr().out)['tests'])
    assert main(one + ['--contract', 'shop.mail.LeterTest']) == 1        # a test that must always run is not dropped because of its spelling
    r = json.loads(capsys.readouterr().out)
    assert r['ok'] is False and 'shop.mail.LeterTest' in r['error']
    assert main(['--path', str(repo), '--file', 'docs/other.md', '--head', 'nowhere']) == 1
    assert json.loads(capsys.readouterr().out)['ok'] is False

def test_a_repository_it_cannot_read_is_an_error_not_an_empty_answer(tmp_path, capsys, monkeypatch):
    import json
    from code_graph.affected import main
    from fixture_repo import _git, _w
    monkeypatch.setenv('CODE_GRAPH_HOME', str(tmp_path / 'home'))
    (tmp_path / 'py').mkdir()
    _git(tmp_path / 'py', 'init', '-q', '-b', 'main')
    _w(tmp_path / 'py', 'app.py', 'def f():\n    return 1\n')
    _git(tmp_path / 'py', 'add', '-A')
    _git(tmp_path / 'py', 'commit', '-qm', 'x')
    assert main(['--path', str(tmp_path / 'py'), '--file', 'app.py']) == 1
    assert '아직 쓸 수 없어요' in json.loads(capsys.readouterr().out)['error']

def test_code_the_root_build_does_not_hold_is_an_error(tmp_path, capsys, monkeypatch):
    """a folder with a build of its own, and a repository with no build at the top: never "nothing to run\""""
    import json
    from code_graph.affected import main
    from fixture_repo import _git, _w
    from fixture_shop import POM, _java
    monkeypatch.setenv('CODE_GRAPH_HOME', str(tmp_path / 'home'))
    repo, demo = make_shop(tmp_path / 'repo'), 'samples/demo/src/main/java/shop/demo/DemoApplication.java'
    _w(repo, 'samples/demo/pom.xml', POM % ('demo', ''))
    _java(repo, 'samples/demo', 'main', 'shop.demo', 'DemoApplication', '@SpringBootApplication\npublic class DemoApplication {\n}', ['org.springframework.boot.autoconfigure.SpringBootApplication'])
    _java(repo, 'samples/demo', 'test', 'shop.demo', 'DemoTest', 'class DemoTest {\n    @Test\n    void starts() {\n        SpringApplication.run(DemoApplication.class);\n    }\n}', ['org.junit.jupiter.api.Test', 'org.springframework.boot.SpringApplication'])
    _git(repo, 'add', '-A'); _git(repo, 'commit', '-qm', 'a sample')
    ask = lambda p: (main(['--path', str(repo), '--file', p]), json.loads(capsys.readouterr().out))
    code, r = ask(O + 'Labels.java')
    assert code == 0 and r['all'] == 8 and not any('Demo' in t['test'] for t in r['tests'])
    code, r = ask(demo)
    assert code == 1 and r['ok'] is False and demo in r['error']
    (repo / 'pom.xml').unlink()
    _git(repo, 'add', '-A'); _git(repo, 'commit', '-qm', 'no build at the top')
    code, r = ask(O + 'Labels.java')
    assert code == 1 and r['ok'] is False and '아직 쓸 수 없어요' in r['error']

@pytest.mark.parametrize('moved', [False, True])
def test_a_module_that_went_or_moved_widens_to_everything(tmp_path, moved):
    from code_graph.affected import Impact, changed, graph_at
    from fixture_repo import _git, _w
    from fixture_shop import POM, _java
    repo = make_shop(tmp_path / 'repo')
    top = (repo / 'pom.xml').read_text(encoding='utf-8')
    (repo / 'pom.xml').write_text(top.replace('</modules>', '<module>tools/job</module></modules>'), encoding='utf-8')
    _w(repo, 'tools/job/pom.xml', POM % ('job', ''))
    _java(repo, 'tools/job', 'main', 'shop.job', 'Nightly', 'public class Nightly {\n    public void run() {\n    }\n}')
    _git(repo, 'add', '-A'); _git(repo, 'commit', '-qm', 'job')
    if moved:
        (repo / 'pom.xml').write_text(top.replace('</modules>', '<module>jobs/night</module></modules>'), encoding='utf-8')
        (repo / 'jobs').mkdir()
        _git(repo, 'mv', 'tools/job', 'jobs/night')
    else:
        (repo / 'pom.xml').write_text(top, encoding='utf-8')
        _git(repo, 'rm', '-rq', 'tools/job')
    _git(repo, 'add', '-A'); _git(repo, 'commit', '-qm', 'gone')
    imp, what = Impact(*graph_at(repo, 'HEAD', tmp_path / 'work')), changed(repo, 'HEAD~1')
    r = imp.select(what)
    assert set(r['tests']) == imp.tests
    assert {w['file']: w['why'] for w in r['widened']}['tools/job/src/main/java/shop/job/Nightly.java'] == '없어진 모듈의 코드'

def test_only_known_kinds_of_links_between_code_are_followed(shop, tmp_path):
    """records of why (decisions, attempts, what blocked) may be linked to code and specs later: they never widen or narrow the answer"""
    import json
    from code_graph.affected import Impact
    src = str(shop.root)
    g = json.loads((Path(src).parent / 'gfy' / 'graphify-out' / 'graph.json').read_text(encoding='utf-8'))
    at = lambda name: next(n['id'] for n in g['nodes'] if n.get('source_file') == O + name and n.get('_callable_class'))
    test = next(n['id'] for n in g['nodes'] if n.get('source_file') == OT + 'LabelsTest.java' and n.get('_callable_class'))
    why = {'id': 'why-1', 'label': 'why', 'source_file': 'openspec/changes/x/record.md', 'file_type': 'rationale', '_origin': 'ast'}
    link = lambda a, b, rel: {'source': a, 'target': b, 'relation': rel, 'source_file': '', 'confidence': 'EXTRACTED'}
    g['nodes'].append(why)
    g['links'] += [link('why-1', at('OrderController.java'), 'references'), link(test, 'why-1', 'references'),       # a known name, an unknown kind of node
                   link(test, at('OrderController.java'), 'decided_because')]                                        # an unknown name between code
    (tmp_path / 'graph.json').write_text(json.dumps(g), encoding='utf-8')
    more = Impact(tmp_path / 'graph.json', src)
    assert more.tests == shop.tests and names(more, O + 'OrderController.java') == names(shop, O + 'OrderController.java')
    assert 'LabelsTest' not in names(more, O + 'OrderController.java')

def test_a_numbered_heading_that_is_not_a_requirement_links_nothing(tmp_path):
    from code_graph.affected_links import Links
    (tmp_path / 'specs').mkdir()
    (tmp_path / 'specs' / 'a.md').write_text('## order-choice-001-D1 why we chose this\n#### Scenario: order-total-001-S1 total\n')
    (tmp_path / 'T.java').write_text('class T { String a = "order-choice-001-D1", b = "order-total-001-S1"; }')
    links = Links(str(tmp_path), {'T.java'}, {'T.java'})
    assert links.of_test == {'T.java': {'order-total-001-S1'}}

def test_a_repository_of_one_module(tmp_path):
    from code_graph.affected import Impact, graph_at, maven_args, report
    imp = Impact(*graph_at(make_single(tmp_path / 'one'), 'HEAD', tmp_path / 'work'))
    ask = lambda p: report(imp, [{'path': p, 'status': 'M', 'lines': None}])
    r = ask('src/main/java/one/Sum.java')
    assert [t['test'] for t in r['tests']] == ['one.SumTest'] and r['tests'][0]['module'] == '.'
    assert r['maven'] == ['-Dtest=one.SumTest', '-Dsurefire.failIfNoSpecifiedTests=false']
    assert ask('src/main/resources/application.yml')['selected'] == 2 and ask('pom.xml')['maven'] == []
    lonely = ask('src/test/java/one/Lonely.java')                      # a helper no test uses is told, not dropped
    assert lonely['selected'] == 0 and lonely['unmatched'][0]['file'] == 'src/test/java/one/Lonely.java'

def test_the_work_folder_is_only_ours(tmp_path):
    from code_graph.affected import graph_at
    repo = make_single(tmp_path / 'one')
    (repo / 'src' / 'note.txt').write_text('not committed')
    with pytest.raises(ValueError):
        graph_at(repo, 'HEAD', repo)
    assert (repo / 'src' / 'note.txt').read_text() == 'not committed'

def test_a_commit_is_read_once_and_old_ones_are_removed(tmp_path, monkeypatch):
    import os, time
    from code_graph import affected, pipeline
    repo, work = make_single(tmp_path / 'one'), tmp_path / 'work'
    git = lambda *a: subprocess.run(['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@example.com', *a], check=True, capture_output=True)
    graph, src = affected.graph_at(repo, 'HEAD', work)
    read = []
    real = pipeline.run_graphify
    monkeypatch.setattr(pipeline, 'run_graphify', lambda *a, **k: read.append(1) or real(*a, **k))
    assert affected.graph_at(repo, 'HEAD', work) == (graph, src) and not read
    first = src
    (src.parent / 'DONE').unlink()                                      # cut off half way: read again
    affected.graph_at(repo, 'HEAD', work)
    assert read == [1]
    for n in range(4):
        (repo / 'a.txt').write_text(str(n))
        git('add', '-A'); git('commit', '-qm', str(n))
        os.utime(src.parent, (time.time() - 9000 + n,) * 2)                # each one older than the next, and all out of use
        _, src = affected.graph_at(repo, 'HEAD', work)
    assert len([d for d in work.iterdir() if d.is_dir()]) == affected.KEEP and src.exists() and not first.exists()

def test_the_answer_is_masked(shop, monkeypatch):
    from code_graph import affected
    L = shop.links_beside
    q = next(q for q in L.requirements if q['title'].startswith('FR-002'))
    monkeypatch.setitem(q, 'title', 'FR-002 write to someone@example.com')
    r = affected.report(shop, [{'path': O + 'Meter.java', 'status': 'M', 'lines': None}])
    assert 'someone@example.com' not in str(r) and any('FR-002' in x['requirement'] for x in r['specs'])

def test_a_wrong_base_is_answered_in_the_same_shape(tmp_path, capsys, monkeypatch):
    import json
    from code_graph.affected import main
    monkeypatch.setenv('CODE_GRAPH_HOME', str(tmp_path / 'home'))
    repo = make_single(tmp_path / 'one')
    for args in (['--base', 'nowhere'], ['--file', 'pom.xml', '--work', str(repo)]):
        assert main(['--path', str(repo), *args]) == 1
        r = json.loads(capsys.readouterr().out)
        assert r['format'] == 'affected-tests/1' and r['ok'] is False and r['repo'] == 'one' and r['error']
    from code_graph import affected
    def slow(*a, **k):
        raise subprocess.TimeoutExpired('graphify', 1)
    monkeypatch.setattr(affected, 'graph_at', slow)                     # reading the code took too long
    assert main(['--path', str(repo), '--file', 'pom.xml']) == 1 and json.loads(capsys.readouterr().out)['ok'] is False
