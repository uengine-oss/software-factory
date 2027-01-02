package muldang.security;

import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.time.LocalDate;
import muldang.org.Member;

/** 다른 프로그램이 API 를 부를 때 쓰는 API 키. 만든 사람과 권한이 같다. */
@Entity
@Table(name = "api_tokens")
public class ApiToken {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    @ManyToOne(fetch = FetchType.LAZY)
    private Member member;
    private String name;
    private String hash;
    private LocalDate createdOn;
    private LocalDate expiresOn;

    protected ApiToken() {
    }

    ApiToken(Member member, String name, String hash, LocalDate createdOn, LocalDate expiresOn) {
        this.member = member;
        this.name = name;
        this.hash = hash;
        this.createdOn = createdOn;
        this.expiresOn = expiresOn;
    }

    Member getMember() {
        return member;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public LocalDate getCreatedOn() {
        return createdOn;
    }

    public LocalDate getExpiresOn() {
        return expiresOn;
    }
}
