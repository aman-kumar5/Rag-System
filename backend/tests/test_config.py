from app.config import Settings


def test_two_gemini_environment_variable_names_load(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "GEMINI_API_KEY=first-test-key\nGEMINI_API_KEY_2=second-test-key\n",
        encoding="utf-8",
    )
    config = Settings(_env_file=env_file)
    assert config.get_active_gemini_keys() == ["first-test-key", "second-test-key"]


def test_model_setting_defaults_to_current_flash_model():
    assert Settings(_env_file=None).GEMINI_MODEL == "gemini-3.8-flash"
