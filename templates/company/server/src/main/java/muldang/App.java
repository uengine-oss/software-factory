package muldang;

import java.time.Clock;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

/** 물당번 기업용 서버. */
@SpringBootApplication
public class App {
    public static void main(String[] args) {
        SpringApplication.run(App.class, args);
    }

    /** 오늘이 며칠인지는 모두 여기에 묻는다. 시험에서는 날짜를 정해 둔 시계로 바꾼다. */
    @Bean
    Clock clock() {
        return Clock.systemDefaultZone();
    }
}
