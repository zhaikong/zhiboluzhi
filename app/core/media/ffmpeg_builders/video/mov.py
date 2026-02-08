from ..base import FFmpegCommandBuilder


class MOVCommandBuilder(FFmpegCommandBuilder):
    def build_command(self) -> list[str]:
        command = self._get_basic_ffmpeg_command()

        if self.segment_record:
            additional_commands = [
                "-map", "0:v",  # 明确映射视频流
                "-map", "0:a",  # 明确映射音频流
                "-c:v", "copy",
                "-c:a", "aac",
                "-f", "segment",
                "-segment_time", str(self.segment_time),
                "-segment_format", "mov",
                "-reset_timestamps", "1",
                "-movflags", "+frag_keyframe+empty_moov+faststart",
                "-flags", "global_header",
                self.full_path,
            ]
        else:
            additional_commands = [
                "-map", "0:v",  # 明确映射视频流
                "-map", "0:a",  # 明确映射音频流
                "-c:v", "copy",
                "-c:a", "aac",
                "-f", "mov",
                "-movflags", "+faststart",
                self.full_path,
            ]

        command.extend(additional_commands)
        return command
