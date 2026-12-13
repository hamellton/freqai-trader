package com.freqaitrader.control;

import org.springframework.boot.SpringApplication;

public class TestControlApplication {

	public static void main(String[] args) {
		SpringApplication.from(ControlApplication::main).with(TestcontainersConfiguration.class).run(args);
	}

}
