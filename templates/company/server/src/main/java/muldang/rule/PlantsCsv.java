package muldang.rule;

import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;

/**
 * 화분 목록 파일 plants.csv 를 읽고 쓴다. 온라인 서비스 「물당번 함께」도 같은 파일을 읽는다.
 * 부서 하나가 한 파일이다. 한 줄이라도 틀리면 아무것도 돌려주지 않고, 몇 번째 행이 왜 틀렸는지 알린다.
 */
public final class PlantsCsv {
    public static final int MOST_PLANTS = 200;
    private static final String HEADER = "name,every_days,last_watered";
    private static final int COLUMNS = 3;
    private static final int SHOWN = 5;

    private PlantsCsv() {
    }

    public static String write(List<PlantEntry> plants) {
        if (plants.size() > MOST_PLANTS) {
            throw new Refused("한 파일에는 화분 " + MOST_PLANTS + "개까지 저장할 수 있습니다. 이 부서에는 " + plants.size()
                + "개가 있어 내보낼 수 없습니다. 부서의 화분 수를 확인해 주세요.");
        }
        StringBuilder text = new StringBuilder(HEADER).append('\n');
        for (PlantEntry plant : plants) {
            text.append(quoted(plant.name())).append(',')
                .append(plant.everyDays()).append(',')
                .append(plant.lastWatered() == null ? "" : plant.lastWatered()).append('\n');
        }
        return text.toString();
    }

    public static List<PlantEntry> read(byte[] file) {
        List<String> lines = new ArrayList<>(List.of(text(file).split("\r?\n", -1)));
        if (lines.get(lines.size() - 1).isEmpty()) {
            lines.remove(lines.size() - 1);
        }
        if (lines.isEmpty() || !lines.get(0).equals(HEADER)) {
            throw new Refused("1번째 행: 첫 행은 " + HEADER + " 로 입력해 주세요.");
        }
        if (lines.size() == 1) {
            throw new Refused("파일에 화분 정보가 없습니다. 가져올 화분 정보를 입력한 뒤 다시 가져와 주세요.");
        }
        if (lines.size() - 1 > MOST_PLANTS) {
            throw new Refused("파일에 담긴 화분이 너무 많습니다. 한 파일에 " + MOST_PLANTS + "개 이하가 되도록 나누어 가져와 주세요.");
        }
        List<PlantEntry> plants = new ArrayList<>();
        List<String> problems = new ArrayList<>();
        for (int i = 1; i < lines.size(); i++) {
            try {
                plants.add(entry(cells(lines.get(i))));
            } catch (Refused e) {
                problems.add((i + 1) + "번째 행: " + e.getMessage());
            }
        }
        if (!problems.isEmpty()) {
            throw new Refused(summary(problems));
        }
        return plants;
    }

    private static String text(byte[] file) {
        try {
            String text = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(file)).toString();
            // 표 계산 프로그램이 맨 앞에 붙이는 보이지 않는 표시(BOM)
            return text.startsWith("\uFEFF") ? text.substring(1) : text;
        } catch (CharacterCodingException e) {
            throw new Refused("파일의 글자를 읽을 수 없습니다. 엑셀에서 「CSV UTF-8」로 저장한 뒤 다시 가져와 주세요.");
        }
    }

    private static PlantEntry entry(List<String> cells) {
        if (cells.size() != COLUMNS) {
            throw new Refused("열이 " + COLUMNS + "개여야 합니다. 현재는 " + cells.size() + "개입니다. 이 행에 입력한 값과 쉼표를 확인해 주세요.");
        }
        // 숫자가 아니면 0 으로 두어 CarePlan 이 거절하게 한다
        int everyDays = cells.get(1).matches("[0-9]{1,3}") ? Integer.parseInt(cells.get(1)) : 0;
        return new PlantEntry(cells.get(0), everyDays, cells.get(2).isEmpty() ? null : day(cells.get(2)));
    }

    private static LocalDate day(String cell) {
        try {
            if (cell.length() == "2027-01-05".length()) {
                return LocalDate.parse(cell);
            }
        } catch (DateTimeParseException e) {
            // 아래에서 알린다
        }
        throw new Refused("마지막으로 물 준 날이 올바르지 않습니다. 실제 날짜를 2027-01-05 형식으로 입력해 주세요.");
    }

    private static String summary(List<String> problems) {
        String first = String.join("\n", problems.subList(0, Math.min(SHOWN, problems.size())));
        int rest = problems.size() - SHOWN;
        return rest > 0 ? first + "\n오류가 있는 행이 " + rest + "개 더 있습니다." : first;
    }

    private static String quoted(String name) {
        return name.contains(",") || name.contains("\"") ? '"' + name.replace("\"", "\"\"") + '"' : name;
    }

    /** 한 줄을 칸으로 나눈다. 큰따옴표로 감싼 칸 안의 쉼표는 글자이고, "" 는 큰따옴표 하나다. */
    private static List<String> cells(String line) {
        List<String> cells = new ArrayList<>();
        int at = 0;
        while (true) {
            StringBuilder cell = new StringBuilder();
            if (line.startsWith("\"", at)) {
                at = readQuoted(line, at + 1, cell);
            } else {
                int comma = line.indexOf(',', at);
                int end = comma < 0 ? line.length() : comma;
                cell.append(line, at, end);
                if (cell.indexOf("\"") >= 0) {
                    throw new Refused("큰따옴표가 포함된 화분 이름의 형식이 올바르지 않습니다. 이름 전체를 큰따옴표로 감싸 주세요.");
                }
                at = end;
            }
            cells.add(cell.toString());
            if (at == line.length()) {
                return cells;
            }
            at++;
        }
    }

    /** 닫는 큰따옴표까지 cell 에 옮기고, 그 다음 자리를 돌려준다. */
    private static int readQuoted(String line, int at, StringBuilder cell) {
        while (true) {
            int quote = line.indexOf('"', at);
            if (quote < 0) {
                throw new Refused("화분 이름을 감싼 큰따옴표가 닫히지 않았습니다. 이름 끝에 닫는 큰따옴표를 넣어 주세요. 이름에는 줄바꿈을 넣을 수 없습니다.");
            }
            cell.append(line, at, quote);
            at = quote + 1;
            if (line.startsWith("\"", at)) {
                cell.append('"');
                at++;
            } else if (at == line.length() || line.charAt(at) == ',') {
                return at;
            } else {
                throw new Refused("닫는 큰따옴표 뒤에 다른 글자가 있습니다. 이름은 큰따옴표 안에 입력하고, 다음 열과는 쉼표로 구분해 주세요.");
            }
        }
    }
}
