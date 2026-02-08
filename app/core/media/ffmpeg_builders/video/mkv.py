from ..base import FFmpegCommandBuilder


class MKVCommandBuilder(FFmpegCommandBuilder):
    def build_command(self) -> list[str]:
        command = self._get_basic_ffmpeg_command()
        if self.segment_record:
            additional_commands = [
                "-flags", "global_header",
                "-map", "0:v",  # 明确映射视频流
                "-map", "0:a",  # 明确映射音频流
                "-c:v", "copy",
                "-c:a", "aac",
                "-f", "segment",
                "-segment_time", str(self.segment_time),
                "-segment_format", "matroska",
                "-reset_timestamps", "1",
                self.full_path,
            ]
        else:
            additional_commands = [
                "-flags", "global_header",
                "-map", "0:v",  # 明确映射视频流
                "-map", "0:a",  # 明确映射音频流
                "-c:v", "copy",
                "-c:a", "copy",
                "-f", "matroska",
                self.full_path,
            ]

        command.extend(additional_commands)
        return command
