from ..base import FFmpegCommandBuilder


class TSCommandBuilder(FFmpegCommandBuilder):
    def build_command(self) -> list[str]:
        command = self._get_basic_ffmpeg_command()
        if self.segment_record:
            additional_commands = [
                "-map", "0:v",  # 明确映射视频流
                "-map", "0:a",  # 明确映射音频流
                "-c:v", "copy",
                "-c:a", "copy",
                "-f", "segment",
                "-segment_time", str(self.segment_time),
                "-segment_format", "mpegts",
                "-reset_timestamps", "1",
                "-mpegts_flags", "+resend_headers",
                "-muxdelay", "0",
                "-muxpreload", "0",
                self.full_path,
            ]
        else:
            additional_commands = [
                "-map", "0:v",  # 明确映射视频流
                "-map", "0:a",  # 明确映射音频流
                "-c:v", "copy",
                "-c:a", "copy",
                "-f", "mpegts",
                "-mpegts_flags", "+resend_headers",
                "-muxdelay", "0",
                "-muxpreload", "0",
                self.full_path,
            ]

        command.extend(additional_commands)
        return command
