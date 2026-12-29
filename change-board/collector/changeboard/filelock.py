"""운영체제별 파일 잠금 — 수집기 · 도구가 같은 상태 파일을 함께 고칠 때 쓰는 잠금 전용 파일에만 건다.

맥 · 리눅스는 fcntl.flock, Windows 는 msvcrt.locking(파일 첫 1바이트). 둘 다 다른 프로세스와도, 같은 프로세스의 다른 열기와도
배타적이고, 파일을 닫거나 프로세스가 끝나면 풀린다. 잠금 파일은 "a+" 로 연다(Windows 에서는 다른 프로세스가 잠근 파일을
"w" 로 열어 비우면 실패할 수 있다 — 내용은 쓰지 않으니 비울 까닭도 없다).

    with filelock.held(path):            # 기다려서 잡고, 끝나면 푼다
        ...
    f = filelock.open_lock(path)
    filelock.lock(f, blocking=False)     # 다른 쪽이 잡고 있으면 BlockingIOError
    filelock.unlock(f); f.close()

이 파일은 change 보드 원본과 software-factory 의 change-board/ 사본이 글자까지 같다(사본을 맞추는 법: 사본의 docs/maintainers/sync-from-source.md).
"""
import contextlib
import errno
import os
import time

try:
    import fcntl
except ImportError:          # Windows
    fcntl = None
    import msvcrt

WAIT_STEP = 0.05             # Windows 에서 기다리는 잠금을 다시 시도하는 간격(초)


def open_lock(path):
    """잠금 파일을 연다(없으면 만들고, 비우지 않는다)."""
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    return open(path, "a+")


def lock(f, blocking=True):
    """배타 잠금. blocking=False 이면 다른 쪽이 잡고 있을 때 곧바로 BlockingIOError(OSError 의 하위)."""
    if fcntl is not None:
        fcntl.flock(f, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        return
    fd = f.fileno()
    while True:
        os.lseek(fd, 0, os.SEEK_SET)
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return
        except OSError:
            if not blocking:
                raise BlockingIOError(errno.EWOULDBLOCK, "다른 쪽이 잠금을 잡고 있음", getattr(f, "name", None))
            time.sleep(WAIT_STEP)


def unlock(f):
    if fcntl is not None:
        fcntl.flock(f, fcntl.LOCK_UN)
        return
    fd = f.fileno()
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    except OSError:          # 이미 풀렸음(닫기 전 두 번 푸는 경우) — 닫으면 어차피 풀린다
        pass


@contextlib.contextmanager
def held(path, blocking=True):
    """잠금 파일을 열어 잡고(blocking=False 면 못 잡을 때 BlockingIOError), 끝나면 풀고 닫는다."""
    f = open_lock(path)
    try:
        lock(f, blocking)
    except BaseException:
        f.close()
        raise
    try:
        yield f
    finally:
        unlock(f)
        f.close()


@contextlib.contextmanager
def appending(path):
    """줄 덧붙이기를 한 번에 하나씩 — Windows 의 O_APPEND 는 끝으로 옮기고 쓰기가 나뉘어, 함께 쓰면 줄이 사라진다.
    맥 · 리눅스는 O_APPEND 한 번이 나뉘지 않으므로 아무것도 하지 않는다. 잠금 파일은 폴더에 하나(`.append.lock`)."""
    if os.name != "nt":
        yield
        return
    with held(os.path.join(os.path.dirname(os.path.abspath(path)), ".append.lock")):
        yield
