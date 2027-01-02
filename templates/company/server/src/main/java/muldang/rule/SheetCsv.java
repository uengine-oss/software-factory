package muldang.rule;

import java.util.ArrayList;
import java.util.List;

/** 엑셀에서 바로 열리는 CSV. 사람이 적은 글이 수식으로 실행되지 않게 막는다. */
public final class SheetCsv {
    // 엑셀이 한글을 깨뜨리지 않고 열도록 맨 앞에 붙이는 보이지 않는 표시(BOM)
    private final StringBuilder text = new StringBuilder("\uFEFF");

    public SheetCsv(Object... titles) {
        row(titles);
    }

    public SheetCsv row(Object... values) {
        List<String> cells = new ArrayList<>();
        for (Object value : values) {
            cells.add(cell(value));
        }
        text.append(String.join(",", cells)).append("\r\n");
        return this;
    }

    @Override
    public String toString() {
        return text.toString();
    }

    private static String cell(Object value) {
        String words = value == null ? "" : value.toString();
        // 숫자는 그대로 두고, 글이 수식을 시작하는 글자로 시작하면 앞에 ' 를 붙인다
        if (!(value instanceof Number) && !words.isEmpty() && "=+-@\t\r\n".indexOf(words.charAt(0)) >= 0) {
            words = "'" + words;
        }
        boolean quoted = words.chars().anyMatch(c -> ",\"\r\n".indexOf(c) >= 0);
        return quoted ? '"' + words.replace("\"", "\"\"") + '"' : words;
    }
}
