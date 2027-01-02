package muldang.api;

import java.util.List;
import org.springframework.data.domain.Page;

/** 목록 한 쪽. page 는 1부터 센다. */
record Rows<T>(List<T> items, int page, int pages, long total) {
    static final int MOST = 100;

    static <T> Rows<T> of(Page<T> found) {
        return new Rows<>(found.getContent(), found.getNumber() + 1, found.getTotalPages(), found.getTotalElements());
    }
}
