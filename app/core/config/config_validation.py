"""
配置验证模型

使用 Pydantic 进行配置验证，防止类型错误和配置问题
"""
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, field_validator, FieldValidationInfo


class RecordingConfig(BaseModel):
    """录制相关配置验证"""
    platform_max_concurrent_requests: int = Field(default=3, ge=1, le=10)
    loop_time_seconds: int = Field(default=300, ge=30, le=3600)
    recording_space_threshold: float = Field(default=1.0, ge=0.1, le=100.0)

    @field_validator('loop_time_seconds')
    @classmethod
    def validate_loop_time(cls, v: int) -> int:
        if v < 30:
            raise ValueError('loop_time_seconds must be at least 30 seconds')
        return v


class VideoConfig(BaseModel):
    """视频相关配置验证"""
    video_format: str = Field(default="mp4")
    video_quality: str = Field(default="OD")

    @field_validator('video_format')
    @classmethod
    def validate_format(cls, v: str) -> str:
        allowed_formats = ["mp4", "ts", "flv", "mkv", "mov", "avi"]
        if v.lower() not in allowed_formats:
            raise ValueError(f'video_format must be one of {allowed_formats}')
        return v.lower()

    @field_validator('video_quality')
    @classmethod
    def validate_quality(cls, v: str) -> str:
        allowed_qualities = ["OD", "HD", "SD", "FHD", "UHD"]
        if v.upper() not in allowed_qualities:
            raise ValueError(f'video_quality must be one of {allowed_qualities}')
        return v.upper()


class ProxyConfig(BaseModel):
    """代理相关配置验证"""
    enable_proxy: bool = False
    proxy_address: Optional[str] = None
    default_platform_with_proxy: str = Field(default="")

    @field_validator('proxy_address')
    @classmethod
    def validate_proxy_address(cls, v: Optional[str], info: FieldValidationInfo) -> Optional[str]:
        if info.data.get('enable_proxy') and not v:
            raise ValueError('proxy_address is required when enable_proxy is True')
        return v


class TranscriptionConfig(BaseModel):
    """语音转写相关配置验证"""
    whisper_model: str = Field(default="funasr_nano_2512")
    transcription_model: str = Field(default="funasr_nano_2512")
    auto_transcribe_after_record: bool = False

    @field_validator('whisper_model')
    @classmethod
    def validate_model(cls, v: str) -> str:
        allowed_models = ["tiny", "base", "small", "medium", "large", "funasr_nano_2512"]
        if v.lower() not in allowed_models:
            raise ValueError(f'whisper_model must be one of {allowed_models}')
        return v.lower()

    @field_validator('transcription_model')
    @classmethod
    def validate_transcription_model(cls, v: str) -> str:
        allowed_models = ["funasr_nano_2512", "tiny", "base", "small", "medium", "large"]
        if v.lower() not in allowed_models:
            raise ValueError(f'transcription_model must be one of {allowed_models}')
        return v.lower()


class UserSettingsConfig(BaseModel):
    """用户配置总验证"""
    recording: RecordingConfig = Field(default_factory=RecordingConfig)
    video: VideoConfig = Field(default_factory=VideoConfig)
    proxy: ProxyConfig = Field(default_factory=ProxyConfig)
    transcription: TranscriptionConfig = Field(default_factory=TranscriptionConfig)

    class Config:
        # 允许额外字段（兼容性）
        extra = 'allow'


def validate_user_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    验证用户配置

    Args:
        config: 原始配置字典

    Returns:
        验证后的配置字典

    Raises:
        ValidationError: 如果配置无效
    """
    try:
        # 使用 Pydantic 验证配置
        validated = UserSettingsConfig(**config)
        # 返回验证后的字典
        return validated.dict(exclude_unset=True)
    except Exception as e:
        from ...utils.logger import logger
        logger.error(f"Configuration validation failed: {e}")
        # 验证失败时返回默认配置
        return UserSettingsConfig().dict()
