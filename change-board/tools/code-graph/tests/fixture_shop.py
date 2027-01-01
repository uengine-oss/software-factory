"""An invented Maven repository for the affected-tests selector: two services, a library both are built from (their promise),
a library only tests use. Every way a change reaches a test that the selector claims to know has one small example here."""
import textwrap
from pathlib import Path

from fixture_repo import _git, _w

POM = '''
    <project xmlns="http://maven.apache.org/POM/4.0.0">
      <modelVersion>4.0.0</modelVersion>
      <groupId>shop</groupId><artifactId>%s</artifactId><version>1</version>%s
    </project>
'''
SPEC = """
    # Acceptance
    ## FR-001 The total follows the price rule
    #### Scenario: order-total-001-S1 one rule
    - **THEN** the rule's price
    #### Scenario: order-total-001-S2 the label
    - **THEN** the label

    ## FR-002 The stock is counted
    #### Scenario: order-stock-001-S1 counted
    - **THEN** the count
    #### Scenario: order-stock-001-S2 nothing left
    - **THEN** zero
"""
def _dep(name, scope=None):
    return f'<dependency><groupId>shop</groupId><artifactId>{name}</artifactId>' + (f'<scope>{scope}</scope>' if scope else '') + '</dependency>'

def _java(root, module, kind, pkg, name, body, imports=()):
    head = f'package {pkg};\n\n' + ''.join(f'import {i};\n' for i in imports) + '\n'
    p = Path(root) / module / 'src' / kind / 'java' / pkg.replace('.', '/') / f'{name}.java'
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(head + textwrap.dedent(body).strip() + '\n', encoding='utf-8')

def make_shop(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    _git(root, 'init', '-q', '-b', 'main')
    _w(root, 'pom.xml', POM % ('shop', '<packaging>pom</packaging><modules>' + ''.join(f'<module>{m}</module>' for m in ('libs/promise', 'libs/testkit', 'services/mail', 'services/order')) + '</modules>'))
    _w(root, 'libs/promise/pom.xml', POM % ('promise', ''))
    _w(root, 'libs/testkit/pom.xml', POM % ('testkit', ''))
    _w(root, 'services/mail/pom.xml', POM % ('mail', f"<dependencies>{_dep('promise')}{_dep('testkit', 'test')}</dependencies>"))
    _w(root, 'services/order/pom.xml', POM % ('order', f"<dependencies>{_dep('promise')}{_dep('testkit', 'test')}{_dep('mail', 'test')}</dependencies>"))
    test, each = 'org.junit.jupiter.api.Test', 'org.junit.jupiter.api.BeforeEach'
    boot = 'org.springframework.boot.autoconfigure.SpringBootApplication'

    _java(root, 'libs/promise', 'main', 'shop.promise', 'OrderPlaced', 'public record OrderPlaced(String id, long amount) {\n}')
    _java(root, 'libs/promise', 'test', 'shop.promise', 'OrderPlacedTest', '''
        class OrderPlacedTest {
            @Test
            void keepsItsShape() {
                new OrderPlaced("1", 2).amount();
            }
        }''', [test])
    _java(root, 'libs/testkit', 'main', 'shop.testkit', 'Names', 'public class Names {\n    public static String any() {\n        return "a";\n    }\n}')

    m = 'services/mail'
    _java(root, m, 'main', 'shop.mail', 'MailApplication', '@SpringBootApplication\npublic class MailApplication {\n    public static void main(String[] args) {\n    }\n}', [boot])
    _java(root, m, 'main', 'shop.mail', 'Letter', '''
        public class Letter {
            public String write(OrderPlaced placed) {
                return placed.id();
            }
        }''', ['shop.promise.OrderPlaced'])
    _java(root, m, 'test', 'shop.mail', 'LetterTest', '''
        class LetterTest {
            @Test
            void writes() {
                new Letter().write(null);
            }
        }''', [test])

    o = 'services/order'
    _w(root, f'{o}/src/main/resources/db/migration/V1__orders.sql', 'create table orders (id varchar(10) primary key);\n')
    _w(root, f'{o}/src/main/resources/application.yml', 'shop:\n  limit: 3\n')
    _java(root, o, 'main', 'shop.order', 'OrderApplication', '@SpringBootApplication\npublic class OrderApplication {\n    public static void main(String[] args) {\n    }\n}', [boot])
    _java(root, o, 'main', 'shop.order', 'PriceRule', 'public interface PriceRule {\n    long price(long amount);\n}')
    _java(root, o, 'main', 'shop.order', 'DiscountRule', '''
        @Component
        class DiscountRule implements PriceRule {
            @Override
            public long price(long amount) {
                return amount - 1;
            }
        }''', ['org.springframework.stereotype.Component'])
    _java(root, o, 'main', 'shop.order', 'Checkout', '''
        public class Checkout {
            private final PriceRule rule;

            public Checkout(PriceRule rule) {
                this.rule = rule;
            }

            public long total(long amount) {
                return rule.price(amount);
            }

            public String label() {
                return Labels.of("total");
            }
        }''')
    _java(root, o, 'main', 'shop.order', 'Labels', 'public class Labels {\n    public static String of(String key) {\n        return key;\n    }\n}')
    _java(root, o, 'main', 'shop.order', 'Stock', '''
        public class Stock {
            private static final String LEFT = "select count(*) from orders where state = 'open'";
            private final Meter meter;

            public Stock(Meter meter) {
                this.meter = meter;
            }

            public int left() {
                return meter.read();
            }
        }''')
    _java(root, o, 'main', 'shop.order', 'Meter', 'public class Meter {\n    private final int start;\n\n    Meter(int start) {\n        this.start = start;\n    }\n\n    int read() {\n        return start;\n    }\n}')
    _java(root, o, 'main', 'shop.order', 'MeterConfiguration', '''
        @Configuration
        class MeterConfiguration {
            @Bean
            Meter meter() {
                return new Meter(7);
            }
        }''', ['org.springframework.context.annotation.Bean', 'org.springframework.context.annotation.Configuration'])
    _java(root, o, 'main', 'shop.order', 'OrderController', '''
        @RestController
        class OrderController {
            @GetMapping("/orders")
            String list() {
                return "[]";
            }
        }''', ['org.springframework.web.bind.annotation.GetMapping', 'org.springframework.web.bind.annotation.RestController'])

    t = 'shop.order'
    _java(root, o, 'test', t, 'AppBase', '''
        @SpringBootTest
        abstract class AppBase {
            @Autowired
            protected MockMvcTester mvc;

            protected MvcTestResult get(String path) {
                return mvc.get().uri(path).exchange();
            }
        }''', ['org.springframework.beans.factory.annotation.Autowired', 'org.springframework.boot.test.context.SpringBootTest',
               'org.springframework.test.web.servlet.assertj.MockMvcTester', 'org.springframework.test.web.servlet.assertj.MvcTestResult'])
    _java(root, o, 'test', t, 'StockFixture', '''
        abstract class StockFixture extends AppBase {
            @Autowired
            Meter meter;

            Stock stock() {
                return new Stock(meter);
            }

            Checkout checkout() {
                return new Checkout(amount -> amount);
            }
        }''', ['org.springframework.beans.factory.annotation.Autowired'])
    _java(root, o, 'test', t, 'StockTest', '''
        class StockTest extends StockFixture {
            @Test
            @Scenario("order-stock-001-S1")
            void counts() {
                stock().left();
            }
        }''', [test])
    _java(root, o, 'test', t, 'OrderApiTest', '''
        class OrderApiTest extends AppBase {
            @Test
            void lists() {
                get("/orders");
            }
        }''', [test])
    _java(root, o, 'test', t, 'CheckoutTest', '''
        class CheckoutTest {
            @Test
            @Scenario("order-total-001-S1")
            void totals() {
                new Checkout(amount -> amount).total(3);
            }
        }''', [test])
    _java(root, o, 'test', t, 'LabelsTest', '''
        class LabelsTest {
            @Test
            @Scenario("order-total-001-S2")
            void names() {
                Labels.of("a");
            }
        }''', [test])
    _java(root, o, 'test', t, 'GuideTest', '''
        class GuideTest {
            @Test
            void guideListsEveryOrder() throws Exception {
                Files.readString(Path.of("../../docs/orders.md"));
            }
        }''', [test, 'java.nio.file.Files', 'java.nio.file.Path'])
    _java(root, o, 'test', t, 'RoundTripTest', '''
        class RoundTripTest {
            @Test
            void letterFollowsOrder() {
                SpringApplication.run(OrderApplication.class);
                SpringApplication.run(MailApplication.class);
            }
        }''', [test, 'org.springframework.boot.SpringApplication', 'shop.mail.MailApplication'])
    _w(root, 'docs/orders.md', '# orders\n')
    _w(root, 'specs/001-order/acceptance.md', SPEC)
    _w(root, 'docs/other.md', '# other\n')
    _git(root, 'add', '-A')
    _git(root, 'commit', '-qm', 'shop')
    return root

def make_single(root):
    """one module: the root pom is the application"""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    _git(root, 'init', '-q', '-b', 'main')
    _w(root, 'pom.xml', POM % ('one', ''))
    test = 'org.junit.jupiter.api.Test'
    _w(root, 'src/main/resources/application.yml', 'a: 1\n')
    for kind, name, body, imports in (
            ('main', 'OneApplication', '@SpringBootApplication\npublic class OneApplication {\n}', ['org.springframework.boot.autoconfigure.SpringBootApplication']),
            ('main', 'Sum', 'public class Sum {\n    int of(int a) {\n        return a;\n    }\n}', []),
            ('main', 'Other', 'public class Other {\n    int of(int a) {\n        return a;\n    }\n}', []),
            ('test', 'SumTest', 'class SumTest {\n    @Test\n    void sums() {\n        new Sum().of(1);\n    }\n}', [test]),
            ('test', 'OtherTest', 'class OtherTest {\n    @Test\n    void others() {\n        new Other().of(1);\n    }\n}', [test]),
            ('test', 'Lonely', 'class Lonely {\n    int nobody() {\n        return 1;\n    }\n}', [])):
        _java(root, '.', kind, 'one', name, body, imports)
    _git(root, 'add', '-A')
    _git(root, 'commit', '-qm', 'one')
    return root
