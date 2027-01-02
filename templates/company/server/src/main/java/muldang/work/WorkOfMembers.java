package muldang.work;

import muldang.org.AssignedWork;
import muldang.plant.Plans;
import org.springframework.stereotype.Component;

/** 조직 쪽이 묻는 것에 답한다. */
@Component
class WorkOfMembers implements AssignedWork {
    private final Works works;
    private final Plans plans;

    WorkOfMembers(Works works, Plans plans) {
        this.works = works;
        this.plans = plans;
    }

    @Override
    public long openWorkOf(long memberId) {
        return works.countOpenOf(memberId);
    }

    @Override
    public void forget(long memberId) {
        plans.forgetWorker(memberId);
    }
}
