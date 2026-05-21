"""
FFmpeg执行器模块
提供统一的FFmpeg命令执行接口，减少重复代码
"""
from pathlib import Path
import subprocess
from rich import print
from dataclasses import dataclass


@dataclass
class CmdResult:
    success: bool
    stdout: bytes | None = None
    stderr: bytes | None = None
    error: str | None = None


def run_ffmpeg_sync(
    cmd: list[str],
    verbose: bool = False,
    input_bytes: bytes | None = None,
    capture_output: bool = True,
) -> CmdResult:
    """
    同步执行 FFmpeg 命令，可捕获 stdout/stderr，支持 stdin 输入
    """
    try:
        if verbose:
            print("执行命令:", " ".join(cmd))
            
        completed = subprocess.run(
            cmd,
            input=input_bytes,
            stdout=subprocess.PIPE if capture_output else None,
            stderr=subprocess.PIPE if capture_output else None,
            check=True
        )
        
        return CmdResult(
            success=True,
            stdout=completed.stdout,
            stderr=completed.stderr
        )
        
    except subprocess.CalledProcessError as e:
        err_msg = f"FFmpeg 执行失败，错误码: {e.returncode}"
        if verbose or capture_output:
            if e.stderr:
                err_msg += f"\nstderr: {e.stderr.decode(errors='ignore')}"
            if e.stdout:
                err_msg += f"\nstdout: {e.stdout.decode(errors='ignore')}"
        return CmdResult(success=False, stdout=e.stdout, stderr=e.stderr, error=err_msg)
    
    except Exception as e:
        return CmdResult(success=False, error=str(e))


def run_ffmpeg_stream(
    cmd: list[str], verbose: bool = False, input_bytes: bytes | None = None
) -> subprocess.Popen:
    """
    流式执行 FFmpeg，返回 Popen 对象，可逐块读取 stdout
    """
    if verbose:
        print("执行命令:", " ".join(cmd))

    pipe = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE if input_bytes else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE if verbose else subprocess.DEVNULL,
        bufsize=0
    )
    
    if input_bytes and pipe.stdin:
        pipe.stdin.write(input_bytes)
        pipe.stdin.close()
        
    return pipe
