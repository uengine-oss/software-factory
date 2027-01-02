package muldang.security;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import javax.sql.DataSource;
import muldang.CannotStart;
import org.springframework.beans.factory.SmartInitializingSingleton;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;

/**
 * 배울 때만 넣는 연습용 부서와 계정. learn 프로필에서만 생기고 H2 가 아니면 멈춘다.
 * 비밀번호는 이 컴퓨터에서 처음 켤 때 무작위로 만들어 로그인 화면에 보인다.
 */
@Component
@Profile("learn")
public class Sample implements SmartInitializingSingleton {
    private final DataSource database;
    private final PasswordEncoder passwords;
    private final Path file;

    Sample(DataSource database, PasswordEncoder passwords, @Value("${muldang.data-dir}") String folder) {
        this.database = database;
        this.passwords = passwords;
        this.file = Path.of(folder, "sample-password.txt");
    }

    @Override
    public void afterSingletonsInstantiated() {
        try (Connection connection = database.getConnection()) {
            if (!connection.getMetaData().getDatabaseProductName().equals("H2")) {
                throw new CannotStart("learn 프로필은 연습용입니다. PostgreSQL 에는 연습용 자료를 넣지 않습니다. H2 데이터베이스를 사용하는 연습 환경에서 실행해 주세요.");
            }
            JdbcTemplate sql = new JdbcTemplate(database);
            if (sql.queryForObject("select count(*) from members", Long.class) == 0) {
                String password = PrivateFile.randomWords();
                // 글자 방식을 적지 않으면 컴퓨터마다 다르게 읽는다(Java 17 의 윈도는 CP949)
                new ResourceDatabasePopulator(false, false, "UTF-8", new ClassPathResource("db/sample.sql")).execute(database);
                sql.update("update members set password_hash = ?", passwords.encode(password));
                PrivateFile.write(file, password);
            }
        } catch (Exception e) {
            throw e instanceof RuntimeException known ? known : new IllegalStateException(e);
        }
    }

    /** 로그인 화면에 보일 연습용 비밀번호. 파일을 지웠으면 null. */
    public String password() {
        try {
            return Files.readString(file).strip();
        } catch (IOException e) {
            return null;
        }
    }
}
