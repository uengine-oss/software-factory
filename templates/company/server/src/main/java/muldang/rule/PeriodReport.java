package muldang.rule;

import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

/** 기간별 현황. 기한이 그 기간에 든 작업을 부서마다 센다. 취소한 작업은 세지 않는다. */
public record PeriodReport(LocalDate from, LocalDate to, List<Line> lines, Line total) {
    /** 작업 하나에서 셈에 쓰는 것만. */
    public record Work(String department, LocalDate dueOn, WorkStatus status, LocalDate doneOn) {
    }

    /** onTimeRate 는 기한 안에 끝내 승인된 비율(%). 작업이 없으면 null. */
    public record Line(String department, long all, long approved, long onTime, long waiting, long late, Long onTimeRate) {
    }

    public static void checkPeriod(LocalDate from, LocalDate to) {
        if (from.isAfter(to)) {
            throw new Refused("시작일이 종료일보다 늦습니다. 시작일과 종료일을 확인해 주세요.");
        }
        if (from.plusYears(1).isBefore(to)) {
            throw new Refused("조회 기간이 너무 깁니다. 시작일부터 종료일까지 1년 이내로 선택해 주세요.");
        }
    }

    public static PeriodReport of(LocalDate from, LocalDate to, List<Work> works, LocalDate today) {
        checkPeriod(from, to);
        List<Work> counted = works.stream().filter(w -> w.status() != WorkStatus.CANCELLED).toList();
        Map<String, List<Work>> byDepartment = counted.stream()
            .collect(Collectors.groupingBy(Work::department, TreeMap::new, Collectors.toList()));
        List<Line> lines = byDepartment.entrySet().stream().map(e -> line(e.getKey(), e.getValue(), today)).toList();
        return new PeriodReport(from, to, lines, line("전체", counted, today));
    }

    private static Line line(String department, List<Work> works, LocalDate today) {
        List<Work> approved = works.stream().filter(w -> w.status() == WorkStatus.APPROVED).toList();
        long onTime = approved.stream().filter(w -> !w.doneOn().isAfter(w.dueOn())).count();
        long waiting = works.stream().filter(w -> w.status() == WorkStatus.REPORTED).count();
        long late = works.stream().filter(w -> w.status().isOpen() && w.dueOn().isBefore(today)).count();
        Long rate = works.isEmpty() ? null : Math.round(onTime * 100.0 / works.size());
        return new Line(department, works.size(), approved.size(), onTime, waiting, late, rate);
    }
}
