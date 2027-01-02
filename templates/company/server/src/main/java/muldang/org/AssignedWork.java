package muldang.org;

/** 사람을 옮기거나 쓰지 못하게 하기 전에 맡은 일을 본다. 작업 쪽이 구현한다. */
public interface AssignedWork {
    long openWorkOf(long memberId);

    /** 관리 계획의 기본 담당에서 뺀다. */
    void forget(long memberId);
}
