package muldang.web;

import jakarta.servlet.http.HttpServletRequest;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import org.springframework.web.util.UriComponentsBuilder;

/** 지금 화면의 주소. 거른 조건을 그대로 둔 채 쪽만 바꾼 주소를 만들고, 때를 적는다. */
record Here(String path, String query, ZoneId zone) {
    private static final DateTimeFormatter TIME = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm");

    static Here of(HttpServletRequest request, ZoneId zone) {
        return new Here(request.getRequestURI(), request.getQueryString(), zone);
    }

    public String page(int number) {
        return UriComponentsBuilder.fromPath(path).query(query).replaceQueryParam("page", number).build(true).toUriString();
    }

    /** 저장된 때를 이 서버가 있는 곳의 시각으로. */
    public String time(Instant at) {
        return TIME.format(at.atZone(zone));
    }
}
